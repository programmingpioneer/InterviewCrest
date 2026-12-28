import json,time,unittest
from urllib.parse import urlsplit,parse_qs
from tempfile import TemporaryDirectory
from pathlib import Path
import httpx,jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import Base,User
from sqlalchemy import select,func
from fastapi.testclient import TestClient

CLIENT="fixture.apps.googleusercontent.com"
BASE="https://stage.example.com"
EMAIL="candidate@gmail.com"


class GoogleOIDCTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.jwk=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.private.public_key()))
        cls.jwk.update(kid="fixture",alg="RS256",use="sig")

    def provider(self,*,forged=False,**overrides):
        from app.integrations.google_oidc import GoogleOIDC
        claims={"iss":"https://accounts.google.com","aud":CLIENT,"sub":"google-subject-1","email":EMAIL,
                "email_verified":True,"name":"Candidate","iat":int(time.time()),"exp":int(time.time())+300}
        claims.update(overrides)
        calls=[]
        def handler(req):
            calls.append(str(req.url))
            if req.url.host=="oauth2.googleapis.com":
                fields=parse_qs(req.content.decode())
                self.assertEqual(fields["redirect_uri"],[BASE+"/api/v1/auth/google/callback"])
                self.assertTrue(len(fields["code_verifier"][0])>=43)
                key=rsa.generate_private_key(public_exponent=65537,key_size=2048) if forged else self.private
                signed=jwt.encode(claims,key,algorithm="RS256",headers={"kid":"fixture"})
                return httpx.Response(200,json={"id_token":signed})
            if str(req.url)=="https://www.googleapis.com/oauth2/v3/certs":
                return httpx.Response(200,json={"keys":[self.jwk]})
            self.fail("Unexpected request")
        client=httpx.Client(transport=httpx.MockTransport(handler))
        self.addCleanup(client.close)
        return GoogleOIDC(CLIENT,"fixture-client-secret",BASE,client=client),calls

    def test_signed_id_token_and_pkce(self):
        provider,calls=self.provider(nonce="fixture-nonce")
        url=provider.authorization_url("fixture-state","fixture-nonce","x"*43)
        fields=parse_qs(urlsplit(url).query)
        self.assertEqual(fields["scope"],["openid email profile"])
        self.assertEqual(fields["code_challenge_method"],["S256"])
        self.assertEqual(fields["state"],["fixture-state"])
        identity=provider.exchange("fixture-code","x"*43,"fixture-nonce")
        self.assertEqual(identity.email,EMAIL)
        self.assertEqual(identity.subject,"google-subject-1")
        self.assertEqual(len(calls),2)

    def test_verified_signed_picture_claim_only(self):
        url="https://lh3.googleusercontent.com/a/fixture=s96-c"
        provider,_=self.provider(nonce="fixture-nonce",picture=url)
        identity=provider.exchange("fixture-code","x"*43,"fixture-nonce")
        self.assertEqual(identity.picture,url)
        self.assertNotIn(url,repr(identity))
        provider,_=self.provider(nonce="fixture-nonce",picture="https://evil.example/avatar")
        self.assertIsNone(provider.exchange("fixture-code","x"*43,"fixture-nonce").picture)

    def test_bad_nonce_audience_issuer_expiration_and_unverified_email(self):
        from app.integrations.google_oidc import GoogleOAuthError
        for overrides in ({"nonce":"wrong"},{"aud":"wrong"},{"iss":"https://wrong.example.com"},
                          {"exp":int(time.time())-60},{"email_verified":False},{"email":"candidate@example.com"}):
            with self.subTest(overrides=overrides),self.assertRaises(GoogleOAuthError):
                args={"nonce":"fixture-nonce"};args.update(overrides)
                provider,_=self.provider(**args)
                provider.exchange("fixture-code","x"*43,"fixture-nonce")


    def test_forged_signature_rejected(self):
        from app.integrations.google_oidc import GoogleOAuthError
        provider,_=self.provider(nonce="fixture-nonce",forged=True)
        with self.assertRaises(GoogleOAuthError):
            provider.exchange("fixture-code","x"*43,"fixture-nonce")


class OAuthRouteTests(unittest.TestCase):
    def setUp(self):
        from app.integrations.google_oidc import GoogleIdentity
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.engine=build_engine(Settings("test",BASE,"","sqlite:///"+Path(self.temp.name,"db.sqlite").as_posix()))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine);self.factory=build_session_factory(self.engine)
        class Provider:
            def authorization_url(self,state,nonce,verifier):
                return "https://accounts.google.com/o/oauth2/v2/auth?state="+state
            def exchange(self,code,verifier,nonce):
                if code!="fixture-code":raise ValueError("Bad code")
                return GoogleIdentity("fixture-sub",EMAIL,"Candidate")
        class Mailer:
            def send(self,*args):raise AssertionError("No real email")
        from app.staging_auth import build_staging_auth
        self.app=build_staging_auth(self.factory,bytes(range(32)),BASE,Mailer(),[EMAIL],google_provider=Provider())

    def login_flow(self,c):
        path="/api/v1/auth/google/"
        r=c.get(path+"start",follow_redirects=False)
        self.assertEqual(r.status_code,303)
        state=parse_qs(urlsplit(r.headers["location"]).query)["state"][0]
        self.assertEqual(c.get(path+"callback",params={"state":"wrong","code":"fixture-code"},follow_redirects=False).status_code,400)
        return c.get(path+"callback",params={"state":state,"code":"fixture-code"},follow_redirects=False),state

    def test_new_account_then_repeat_login_no_duplicate_or_replay(self):
        from app.db.models import GoogleIdentityLink,WelcomeMailJob
        with TestClient(self.app,base_url=BASE) as c:
            r,state=self.login_flow(c)
            self.assertEqual(r.status_code,200,r.text)
            self.assertIn('href="/"' ,r.text)
            self.assertEqual(c.get("/api/v1/auth/me").status_code,200)
            self.assertEqual(c.get("/api/v1/auth/google/callback",params={"state":state,"code":"fixture-code"},follow_redirects=False).status_code,400)
            self.assertEqual(self.login_flow(c)[0].status_code,200)
        with self.factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(User)),1)
            self.assertEqual(db.scalar(select(func.count()).select_from(GoogleIdentityLink)),1)
            self.assertEqual(db.scalar(select(func.count()).select_from(WelcomeMailJob)),1)

    def test_existing_email_not_silently_linked(self):
        from app.db.models import utcnow,GoogleIdentityLink
        with self.factory.begin() as db:
            db.add(User(name="Existing",email=EMAIL,password_hash="fixture",role="candidate",verified_at=utcnow()))
        with TestClient(self.app,base_url=BASE) as c:
            self.assertEqual(self.login_flow(c)[0].status_code,409)
            self.assertEqual(c.get("/api/v1/auth/me").status_code,401)
        with self.factory() as db:self.assertIsNone(db.scalar(select(GoogleIdentityLink)))

    def test_state_requires_originating_browser_and_unexpired_database_row(self):
        from app.db.models import GoogleLoginAttempt,utcnow
        from datetime import timedelta
        with TestClient(self.app,base_url=BASE) as c,TestClient(self.app,base_url=BASE) as another:
            start=c.get("/api/v1/auth/google/start",follow_redirects=False)
            state=parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            callback="/api/v1/auth/google/callback"
            params={"state":state,"code":"fixture-code"}
            self.assertEqual(another.get(callback,params=params,follow_redirects=False).status_code,400)
            with self.factory.begin() as db:
                db.scalar(select(GoogleLoginAttempt)).expires_at=utcnow()-timedelta(seconds=1)
            self.assertEqual(c.get(callback,params=params,follow_redirects=False).status_code,400)
            self.assertEqual(c.get("/api/v1/auth/me").status_code,401)

    def test_provider_disabled_by_default(self):
        from app.staging_auth import build_staging_auth
        app=build_staging_auth(self.factory,bytes(range(32)),BASE,object(),[EMAIL])
        with TestClient(app,base_url=BASE) as c:
            self.assertEqual(c.get("/api/v1/auth/google/start").status_code,404)
