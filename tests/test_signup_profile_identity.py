"""Signup identity: unique editable usernames, verified Google avatar, named welcome."""
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit
import httpx
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from app.db.models import Base, CandidateWorkspaceProfile, User, utcnow
from app.db.session import build_session_factory
from app.integrations.google_oidc import GoogleIdentity
from app.integrations.staging_media import StagingMediaStore
from app.staging_product import build_staging_product
from tests.test_cloud_staging_adapters import MemoryS3
from tests.test_staging_auth_delivery import FakeMailer

BASE="https://testserver"
AUTH="/api/v1/auth/"
PHOTO="https://lh3.googleusercontent.com/a/fixture=s96-c"

def png():
    buf=io.BytesIO()
    Image.new("RGB",(32,32),"green").save(buf,"PNG")
    return buf.getvalue()

class SignupIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        engine=create_engine("sqlite:///"+(Path(tmp.name)/"signup.db").as_posix())
        self.addCleanup(engine.dispose);Base.metadata.create_all(engine)
        self.factory=build_session_factory(engine)
        self.mailer=FakeMailer()
        self.s3=MemoryS3()
        self.photo_calls=[]
        parent=self
        class Provider:
            def authorization_url(self,state,nonce,verifier):
                return "https://accounts.google.com/o/oauth2/v2/auth?state="+state
            def exchange(self,code,verifier,nonce):
                if code!="fixture-code":raise ValueError()
                return GoogleIdentity("fixture-sub","google@gmail.com","Sufyan Khan",picture=PHOTO)
            def fetch_avatar(self,picture):
                from app.integrations.google_oidc import fetch_google_avatar
                def handler(request):
                    parent.photo_calls.append(str(request.url))
                    return httpx.Response(200,stream=httpx.ByteStream(png()),headers={"Content-Type":"image/png"})
                with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                    return fetch_google_avatar(picture,client)
        self.app=build_staging_product(self.factory,b"x"*32,BASE,self.mailer,
            ["first@example.com","second@example.com","google@gmail.com"],
            google_provider=Provider(),guest_agents=None,media_store=StagingMediaStore(self.s3,"interviewcrest-staging-media"))
        self.c=TestClient(self.app,base_url=BASE,headers={"Origin":BASE})
        self.addCleanup(self.c.close)

    def signup(self,email):
        data={"email":email,"name":"Sufyan Khan","password":"valid fixture password"}
        register=self.c.post(AUTH+"register",json=data)
        self.assertEqual(register.status_code,202)
        self.assertTrue(self.app.state.mail_tick())
        otp=self.mailer.sent[-1][2]
        verify=self.c.post(AUTH+"verify",json={"email":email,"challenge_id":register.json()["challenge_id"],"code":otp})
        self.assertEqual(verify.status_code,200,verify.text)
        self.assertTrue(self.app.state.mail_tick())
        self.assertEqual(self.mailer.sent[-1][:3],("welcome",email,"Sufyan Khan"))
        self.assertEqual(self.c.post(AUTH+"login",json={"email":email,"password":data["password"]}).status_code,200)
        return self.c.get(AUTH+"workspace-profile").json()

    def google(self):
        r=self.c.get(AUTH+"google/start",follow_redirects=False)
        state=parse_qs(urlsplit(r.headers["location"]).query)["state"][0]
        return self.c.get(AUTH+"google/callback",params={"state":state,"code":"fixture-code"},follow_redirects=False)

    def test_unique_natural_handle_and_welcome_on_verified_signup(self):
        first=self.signup("first@example.com")
        second=self.signup("second@example.com")
        self.assertEqual(first["handle"],"sufyan-khan")
        self.assertRegex(second["handle"],r"^sufyan-khan-[a-z0-9]+$")
        self.assertFalse(first["public_enabled"])
        self.assertFalse(second["public_enabled"])
        self.assertEqual(second["email"],"second@example.com")

    def test_google_private_profile_and_repeat_login_never_overwrites(self):
        r=self.google()
        self.assertEqual(r.status_code,200,r.text)
        profile=self.c.get(AUTH+"workspace-profile").json()
        self.assertEqual(profile["handle"],"sufyan-khan")
        self.assertEqual((profile["name"],profile["email"]),("Sufyan Khan","google@gmail.com"))
        self.assertFalse(profile["public_enabled"])
        self.assertTrue(profile["has_avatar"])
        self.assertTrue(self.c.get(AUTH+"navbar").json()["has_avatar"])
        image=self.c.get(AUTH+"workspace-image/avatar")
        self.assertEqual(image.status_code,200)
        self.assertEqual(image.headers["cache-control"],"no-store")
        with TestClient(self.app,base_url=BASE) as guest:
            self.assertEqual(guest.get(AUTH+"workspace-image/avatar").status_code,401)
        self.assertEqual(self.photo_calls,[PHOTO])
        self.assertTrue(self.app.state.mail_tick())
        self.assertEqual(self.mailer.sent[-1][:3],("welcome","google@gmail.com","Sufyan Khan"))
        with self.factory.begin() as db:
            user=db.scalar(select(User).where(User.email=="google@gmail.com"))
            user.name="Edited Candidate"
            db.get(CandidateWorkspaceProfile,user.id).handle="edited-handle"
        self.assertEqual(self.c.delete(AUTH+"workspace-image/avatar").status_code,200)
        self.assertEqual(self.google().status_code,200)
        edited=self.c.get(AUTH+"workspace-profile").json()
        self.assertEqual((edited["name"],edited["handle"]),("Edited Candidate","edited-handle"))
        self.assertFalse(edited["has_avatar"])
        self.assertEqual(self.photo_calls,[PHOTO])
        self.assertFalse(self.app.state.mail_tick())

    def test_existing_google_identity_without_workspace_initialized_once(self):
        from app.db.models import GoogleIdentityLink
        with self.factory.begin() as db:
            user=User(name="Existing Candidate",email="google@gmail.com",password_hash="old-hash",verified_at=utcnow(),role="candidate")
            db.add(user);db.flush()
            db.add(GoogleIdentityLink(subject="fixture-sub",user_id=user.id,created_at=utcnow()))
        self.assertEqual(self.google().status_code,200)
        profile=self.c.get(AUTH+"workspace-profile").json()
        self.assertEqual(profile["name"],"Existing Candidate")
        self.assertEqual(profile["handle"],"existing-candidate")
        self.assertTrue(profile["has_avatar"])
        self.assertFalse(self.app.state.mail_tick())
        self.assertEqual(self.c.delete(AUTH+"workspace-image/avatar").status_code,200)
        self.assertEqual(self.google().status_code,200)
        self.assertFalse(self.c.get(AUTH+"workspace-profile").json()["has_avatar"])
        self.assertEqual(self.photo_calls,[PHOTO])

    def test_photo_fetch_only_safe_bounded_image(self):
        from app.integrations.google_oidc import fetch_google_avatar
        requests=[]
        def handler(request):
            requests.append(str(request.url))
            return httpx.Response(302,headers={"Location":"https://bad.example/private"})
        with httpx.Client(transport=httpx.MockTransport(handler),follow_redirects=True) as client:
            for url in ("http://lh3.googleusercontent.com/a/1","https://lh3.googleusercontent.com.evil.example/a/1","https://x@lh3.googleusercontent.com/a/1","https://lh3.googleusercontent.com:8443/a/1","https://127.0.0.1/a/1"):
                self.assertIsNone(fetch_google_avatar(url,client))
            self.assertIsNone(fetch_google_avatar(PHOTO,client))
        self.assertEqual(requests,[PHOTO])

    def test_photo_rejects_oversize_and_invalid_mime_or_image(self):
        from app.integrations.google_oidc import fetch_google_avatar
        cases=[
            (png(),{"Content-Type":"text/html"}),
            (b"<script>bad</script>",{"Content-Type":"image/png"}),
            (png(),{"Content-Type":"image/png","Content-Length":"1048577"}),
            (b"x"*1048577,{"Content-Type":"image/png"}),
        ]
        for data,headers in cases:
            with self.subTest(headers=headers,length=len(data)),httpx.Client(transport=httpx.MockTransport(
                lambda request:httpx.Response(200,stream=httpx.ByteStream(data),headers=headers))) as client:
                self.assertIsNone(fetch_google_avatar(PHOTO,client))

    def test_full_media_quota_does_not_block_google_signup(self):
        for _ in range(20):self.assertTrue(self.app.state.workspace_media_limiter.allow("all-upload-attempts",20,86400))
        self.assertEqual(self.google().status_code,200)
        profile=self.c.get(AUTH+"workspace-profile").json()
        self.assertEqual(profile["handle"],"sufyan-khan")
        self.assertFalse(profile["has_avatar"])
        self.assertEqual(self.photo_calls,[])
        self.assertFalse(self.s3.objects)

    def test_avatar_background_does_not_overwrite_active_custom_photo(self):
        self.assertEqual(self.google().status_code,200)
        old=self.c.get(AUTH+"workspace-image/avatar").content
        user_id=self.c.get(AUTH+"me").json()["id"]
        from app.modules.auth.workspace_router import encode_photo
        raw=io.BytesIO();Image.new("RGB",(48,48),"blue").save(raw,"PNG")
        data=encode_photo(raw.getvalue(),"avatar")
        self.assertFalse(self.app.state.workspace_media.upload(user_id,"avatar",data,only_if_absent=True))
        self.assertEqual(self.c.get(AUTH+"workspace-image/avatar").content,old)

    def test_welcome_carries_escaped_name(self):
        from app.integrations.email_templates import render_email
        mail=render_email("welcome","Amina & Co",BASE)
        self.assertIn("Amina & Co",mail.text)
        self.assertIn("Amina &amp; Co",mail.html)
        self.assertNotIn("Amina & Co",mail.html)

if __name__=="__main__":unittest.main()
