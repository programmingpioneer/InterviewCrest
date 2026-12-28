"""Local VS Code staging workspace authority and email scope; no network calls."""
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from app.db.models import Base,Category
from app.db.session import build_session_factory
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.staging_product import build_staging_product
from app.integrations.staging_mail import BrevoStagingMailer, MailDeliveryError
from tests.test_staging_auth_pages import FixtureProvider
from tests.test_staging_auth_delivery import FakeMailer

ORIGIN="http://localhost:8778"
class LocalStagingWorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        eng=create_engine("sqlite:///"+(Path(temp.name)/"test.sqlite").as_posix());self.addCleanup(eng.dispose)
        Base.metadata.create_all(eng);self.factory=build_session_factory(eng)
        with self.factory.begin() as db:db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
    def app(self,origin=ORIGIN):
        return build_staging_product(self.factory,b"x"*32,origin,FakeMailer(),["candidate@example.com"],
            google_provider=FixtureProvider(),guest_agents=None,allow_local_staging_workspace=True)
    def test_local_workspace_real_routes_no_preview_otp(self):
        with patch.dict("os.environ",{"IC_ENV":"development","RENDER":"false"}):
            with TestClient(self.app(),base_url=ORIGIN,headers={"Origin":ORIGIN}) as c:
                self.assertEqual(c.get("/guest/setup").status_code,200)
                r=c.post("/api/v1/auth/register",json={"email":"candidate@example.com","name":"Candidate","password":"Long test password"})
                self.assertEqual(r.status_code,202)
                self.assertNotIn("preview_code",r.json())
                self.assertEqual(c.post("/api/v1/auth/register",json={"email":"candidate@example.com","name":"Candidate","password":"Long test password"},headers={"Origin":"https://foreign.example"}).status_code,403)
    def test_loopback_exception_cannot_enable_network_or_production(self):
        with patch.dict("os.environ",{"IC_ENV":"development","RENDER":"false"}):
            for origin in ("http://localhost:8777","http://0.0.0.0:8778","http://example.com:8778","https://example.com"):
                with self.subTest(origin=origin),self.assertRaises(ValueError):self.app(origin)
        for config in ({"IC_ENV":"production","RENDER":"false"},{"IC_ENV":"development","RENDER":"true"}):
            with patch.dict("os.environ",config),self.assertRaises(ValueError):self.app()
    def test_mailer_loopback_exception_explicit_and_hosted_guard(self):
        with patch.dict("os.environ",{"IC_ENV":"development","RENDER":"false"}):
            with self.assertRaises(MailDeliveryError):BrevoStagingMailer("fixture-key","sender@example.com",ORIGIN,["candidate@example.com"])
            m=BrevoStagingMailer("fixture-key","sender@example.com",ORIGIN,["candidate@example.com"],allow_local_staging_workspace=True)
            self.assertEqual(m._base,ORIGIN)
            with self.assertRaises(MailDeliveryError):BrevoStagingMailer("fixture-key","sender@example.com","http://other.example",["candidate@example.com"],allow_local_staging_workspace=True)
        with patch.dict("os.environ",{"IC_ENV":"production","RENDER":"true"}),self.assertRaises(MailDeliveryError):
            BrevoStagingMailer("fixture-key","sender@example.com",ORIGIN,["candidate@example.com"],allow_local_staging_workspace=True)

class LocalEnvironmentBootstrapTests(unittest.TestCase):
    def test_legacy_protected_values_are_injected_only_into_process_environment(self):
        import os
        from secrets import token_hex,token_urlsafe
        from types import SimpleNamespace
        from scripts import launch_staging_workspace as launch
        password=token_urlsafe(24)
        access=token_urlsafe(24);secret=token_urlsafe(32);mail=token_urlsafe(24)
        signing=token_hex(32);oauth=token_urlsafe(24)
        values={"r2":{"access":access,"secret":secret},"brevo":{"key":mail},"runtime":{"secret":signing}}
        with patch.dict(os.environ,{},clear=True),patch.object(launch,"read_runtime_password",return_value=password),patch.object(launch,"read_protected",side_effect=values.get),patch.object(launch,"load_client",return_value=SimpleNamespace(client_id="fixture.apps.googleusercontent.com",secret=oauth)),patch.object(launch,"save_protected") as save:
            launch.populate_local_environment(Path("synthetic-client.json"))
            self.assertEqual(os.environ["IC_R2_SECRET_ACCESS_KEY"],secret)
            self.assertEqual(os.environ["IC_BREVO_API_KEY"],mail)
            self.assertEqual(os.environ["IC_SECRET_KEY"],signing)
            self.assertEqual(os.environ["IC_GOOGLE_CLIENT_SECRET"],oauth)
            self.assertIn(password,os.environ["IC_DATABASE_URL"])
            save.assert_not_called()
            # A complete explicit environment must not reopen protected credentials.
            with patch.object(launch,"read_runtime_password",side_effect=AssertionError()),patch.object(launch,"read_protected",side_effect=AssertionError()),patch.object(launch,"load_client",side_effect=AssertionError()):
                launch.populate_local_environment(None)
