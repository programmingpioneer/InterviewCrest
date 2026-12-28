"""Staging UI and verified provider handoff without external network calls."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit,parse_qs
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.db.models import Base
from app.db.session import build_session_factory
from app.integrations.google_oidc import GoogleIdentity
from app.staging_auth import build_staging_auth

BASE="https://testserver"
EMAIL="candidate@gmail.com"
class FixtureProvider:
    def authorization_url(self,state,nonce,verifier):
        return "https://accounts.google.com/o/oauth2/v2/auth?state="+state
    def exchange(self,code,verifier,nonce):
        if code!="fixture-code":raise ValueError()
        return GoogleIdentity("fixture-sub",EMAIL,"Candidate")
class AuthPagesTest(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.engine=create_engine("sqlite:///"+(Path(self.temp.name)/"db.sqlite").as_posix())
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)
    def app(self,provider=None):
        return build_staging_auth(self.factory,b"x"*32,BASE,object(),[EMAIL],google_provider=provider,include_auth_pages=True)
    def test_shared_auth_page_real_google_link_and_clean_copy(self):
        with TestClient(self.app(FixtureProvider()),base_url=BASE) as c:
            for path in ("/login","/register","/verify-email","/forgot-password","/reset-password"):
                r=c.get(path);self.assertEqual(r.status_code,200)
                self.assertNotIn("Local preview",r.text);self.assertNotIn("Local email delivery is simulated",r.text)
                self.assertNotIn("72 bytes max",r.text)
                self.assertEqual(r.headers["cache-control"],"no-store")
                if path in ("/login","/register"):
                    self.assertIn('href="/api/v1/auth/google/start"',r.text)
                    self.assertNotIn("Not configured",r.text)
                    google=r.text.index('href="/api/v1/auth/google/start"')
                    field=r.text.index('name="email"')
                    self.assertLess(google,field,"Google option must come before email fields")
                    self.assertIn('Or continue with email',r.text)

            self.assertEqual(c.get("/v2-static/stitch-auth-layout.css").status_code,200)
    def test_disabled_provider_has_no_active_link(self):
        with TestClient(self.app(),base_url=BASE) as c:
            self.assertNotIn('href="/api/v1/auth/google/start"',c.get("/login").text)
            self.assertIn("Temporarily unavailable",c.get("/login").text)
    def test_callback_commits_first_party_document_preserves_strict_cookie(self):
        with TestClient(self.app(FixtureProvider()),base_url=BASE) as c:
            r=c.get("/api/v1/auth/google/start",follow_redirects=False)
            state=parse_qs(urlsplit(r.headers["location"]).query)["state"][0]
            r=c.get("/api/v1/auth/google/callback",params={"state":state,"code":"fixture-code"},follow_redirects=False)
            self.assertEqual(r.status_code,200)
            self.assertIn('href="/"',r.text)
            self.assertIn('http-equiv="refresh"',r.text)
            self.assertIn('class="ic-auth-transition"',r.text)
            self.assertIn('aria-live="polite"',r.text)
            self.assertIn('interviewcrest-owner-logo-hd.svg',r.text)
            self.assertIn('prefers-reduced-motion',r.text)

            self.assertLess(r.text.index('/v2-static/auth-google-success.js'),r.text.index('http-equiv="refresh"'))

            self.assertIn("SameSite=strict",r.headers["set-cookie"])
            self.assertEqual(c.get("/api/v1/auth/me").status_code,200)
    def test_staging_product_uses_actual_home_and_auth_routes(self):
        from app.staging_product import build_staging_product
        from app.db.models import Category
        from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
        with self.factory.begin() as db:
            db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        app=build_staging_product(self.factory,b"x"*32,BASE,object(),[EMAIL],google_provider=FixtureProvider(),guest_agents=None)
        with TestClient(app,base_url=BASE) as c:
            for path in ("/","/guest/setup","/articles","/login","/register","/verify-email"):
                self.assertEqual(c.get(path).status_code,200,path)
            self.assertIn('href="/api/v1/auth/google/start"',c.get("/login").text)
            self.assertEqual(c.get("/api/v1/health").status_code,200)
            self.assertEqual(c.get("/docs").status_code,404)
            self.assertEqual(c.get("/v2-static/studio-preview/index.html").status_code,404)
            reject=c.post("/api/v1/auth/workspace-image/avatar",headers={"Origin":"https://evil.example"},json={})
            self.assertEqual(reject.status_code,403)
            unavailable=c.post("/api/v1/auth/workspace-image/avatar",headers={"Origin":BASE},json={})
            self.assertEqual(unavailable.status_code,503)
            self.assertEqual(unavailable.headers["X-Content-Type-Options"],"nosniff")
            start=c.get("/api/v1/auth/google/start",follow_redirects=False)
            state=parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            self.assertEqual(c.get("/api/v1/auth/google/callback",params={"state":state,"code":"fixture-code"},follow_redirects=False).status_code,200)
            self.assertEqual(c.get("/guest/history").status_code,200)
    def test_report_intent_requires_owned_completed_session(self):
        from app.db.models import Category,GuestInterview,utcnow
        from app.modules.interviews.guest import digest
        from datetime import timedelta
        import json
        report_id="ab"*16
        token="a"*43
        with self.factory.begin() as db:
            cat=Category(slug="fixture",name="Fixture");db.add(cat);db.flush()
            db.add(GuestInterview(id=report_id,owner_digest=digest(token),category_id=cat.id,expires_at=utcnow()+timedelta(hours=1),state=json.dumps({"finished":True})))
        for owns in (False,True):
            with self.subTest(owns=owns),TestClient(self.app(FixtureProvider()),base_url=BASE) as c:
                if owns:c.cookies.set("ic_guest",token)
                start=c.get("/api/v1/auth/google/start",params={"guest_report":report_id},follow_redirects=False)
                state=parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
                r=c.get("/api/v1/auth/google/callback",params={"state":state,"code":"fixture-code"},follow_redirects=False)
                self.assertEqual(r.status_code,200)
                target=f"/guest/score/{report_id}?open=1" if owns else "/"
                self.assertIn('href="'+target+'"',r.text)
if __name__=="__main__":unittest.main()
