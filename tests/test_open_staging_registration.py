"""Owner-approved open registration in staging; only genuine queued transactional flows."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from sqlalchemy import create_engine,select,func
from fastapi.testclient import TestClient
from app.db.models import Base,User
from app.db.session import build_session_factory
from app.staging_product import build_staging_product
from app.integrations.staging_mail import BrevoStagingMailer,MailDeliveryError
from tests.test_staging_auth_delivery import FakeMailer
from tests.test_staging_auth_pages import FixtureProvider
import httpx

BASE="http://localhost:8778"
class OpenStagingTests(unittest.TestCase):
    def test_registration_no_recipient_prompt_verified_outbox(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        engine=create_engine("sqlite:///"+(Path(temp.name)/"test.db").as_posix())
        self.addCleanup(engine.dispose);Base.metadata.create_all(engine)
        factory=build_session_factory(engine);mailer=FakeMailer()
        with patch.dict("os.environ",{"IC_ENV":"development","RENDER":"false"}):
            app=build_staging_product(factory,b"x"*32,BASE,mailer,(),google_provider=FixtureProvider(),guest_agents=None,
                open_registration=True,allow_local_staging_workspace=True)
            with TestClient(app,base_url=BASE,headers={"Origin":BASE}) as c:
                email="new.candidate@example.com"
                r=c.post("/api/v1/auth/register",json={"email":email,"name":"New Candidate","password":"Long test password"})
                self.assertEqual(r.status_code,202);self.assertNotIn("preview_code",r.json())
                self.assertTrue(app.state.mail_tick());self.assertEqual(mailer.sent[-1][1],email)
                code=mailer.sent[-1][2]
                r=c.post("/api/v1/auth/verify",json={"email":email,"challenge_id":r.json()["challenge_id"],"code":code})
                self.assertEqual(r.status_code,200)
                self.assertTrue(app.state.mail_tick());self.assertEqual(mailer.sent[-1][0],"welcome")
                self.assertEqual(c.post("/api/v1/auth/login",json={"email":email,"password":"Long test password"}).status_code,200)
    def test_open_mailer_requires_explicit_policy(self):
        client=httpx.Client(transport=httpx.MockTransport(lambda r:httpx.Response(201,json={"messageId":"fixture"})))
        self.addCleanup(client.close)
        with self.assertRaises(MailDeliveryError):
            BrevoStagingMailer("fixture-key","sender@example.com","https://stage.example.com",(),client=client)
        mailer=BrevoStagingMailer("fixture-key","sender@example.com","https://stage.example.com",(),client=client,open_registration=True)
        self.assertEqual(mailer.send("verification","new@example.com","123456","fixture"),"fixture")
        with self.assertRaises(MailDeliveryError):mailer.send("unknown","new@example.com","123456","fixture")
    def test_hosted_open_registration_requires_explicit_config(self):
        from app.staging_runtime import prepare_runtime
        from tests.test_staging_runtime import StagingRuntimeTests
        env=StagingRuntimeTests().env();env.pop("IC_STAGING_ALLOWED_RECIPIENTS");env["IC_STAGING_OPEN_REGISTRATION"]="true"
        with patch("boto3.client"):
            runtime=prepare_runtime(env);self.addCleanup(runtime.close)
            self.assertTrue(runtime.open_registration)
            self.assertEqual(runtime.recipients,())
