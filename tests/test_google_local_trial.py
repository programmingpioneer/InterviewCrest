import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import Base


class GoogleLocalTrialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.engine=build_engine(Settings("test","http://localhost:8778","","sqlite:///"+(self.root/"test.db").as_posix()))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)

    def test_downloaded_config_must_match_project_and_callback(self):
        from scripts.google_local_trial import load_client
        path=self.root/"fixture.json"
        config={"web":{"project_id":"interviewcrest-519012","client_id":"fixture.apps.googleusercontent.com",
            "client_secret":"fixture-secret","redirect_uris":["http://localhost:8778/api/v1/auth/google/callback"]}}
        path.write_text(json.dumps(config),encoding="utf-8")
        result=load_client(path)
        self.assertNotIn("fixture-secret",repr(result))
        config["web"]["project_id"]="docodive"
        path.write_text(json.dumps(config),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"InterviewCrest"):
            load_client(path)

    def test_local_trial_only_explicit_loopback_and_secure_state(self):
        from scripts.google_local_trial import create_trial_app
        from app.integrations.google_oidc import GoogleIdentity
        class FakeProvider:
            def authorization_url(self,state,nonce,verifier):return "https://accounts.google.com/o/oauth2/v2/auth?state="+state
            def exchange(self,*_):return GoogleIdentity("trial-sub","candidate@gmail.com","Trial User")
        app=create_trial_app(self.factory,bytes(range(32)),FakeProvider(),["candidate@gmail.com"])
        with TestClient(app,base_url="http://localhost:8778") as c:
            self.assertEqual(c.get("/").status_code,200)
            r=c.get("/api/v1/auth/google/start",follow_redirects=False)
            self.assertEqual(r.status_code,303)
            self.assertIn("Secure",r.headers["set-cookie"])
            self.assertIn("HttpOnly",r.headers["set-cookie"])
            self.assertEqual(c.get("/docs").status_code,404)
            self.assertEqual(c.get("/",headers={"Host":"example.com"}).status_code,400)

    def test_staging_factory_still_refuses_loopback_http_by_default(self):
        from app.staging_auth import build_staging_auth
        with self.assertRaisesRegex(ValueError,"HTTPS"):
            build_staging_auth(self.factory,bytes(range(32)),"http://localhost:8778",object(),["candidate@gmail.com"])

    def test_local_trial_refuses_release_environments(self):
        from scripts.google_local_trial import create_trial_app
        with patch.dict("os.environ",{"IC_ENV":"production"}):
            with self.assertRaisesRegex(ValueError,"local"):
                create_trial_app(self.factory,bytes(range(32)),object(),["candidate@gmail.com"])
