"""Actual authenticated staging routes, isolated SQL and fake S3 transport."""
import io
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.db.models import Base, User, AuthSession, utcnow
from app.db.session import build_session_factory
from app.modules.auth.security import token_digest
from app.integrations.staging_media import StagingMediaStore
from app.staging_product import build_staging_product
from tests.test_cloud_staging_adapters import MemoryS3
from tests.test_staging_auth_pages import FixtureProvider

BASE="https://testserver"
PATH="/api/v1/auth/workspace-image/avatar"

class FailingS3(MemoryS3):
    fail=False
    def put_object(self,**kw):
        super().put_object(**kw)
        if self.fail:raise TimeoutError("private fixture")
class WorkspaceMediaTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        engine=create_engine("sqlite:///"+(Path(tmp.name)/"test.db").as_posix())
        self.addCleanup(engine.dispose);Base.metadata.create_all(engine)
        self.factory=build_session_factory(engine)
        with self.factory.begin() as db:
            for name in ("first","second"):
                u=User(name=name,email=name+"@example.com",password_hash="fixture",verified_at=utcnow())
                db.add(u);db.flush()
                db.add(AuthSession(user_id=u.id,token_digest=token_digest(name),expires_at=utcnow()+timedelta(hours=1)))
        self.s3=FailingS3()
        self.app=build_staging_product(self.factory,b"x"*32,BASE,object(),["first@example.com"],google_provider=FixtureProvider(),guest_agents=None,media_store=StagingMediaStore(self.s3,"interviewcrest-staging-media"))
        self.client=TestClient(self.app,base_url=BASE);self.addCleanup(self.client.close)
        self.client.cookies.set("ic_session","first")
    def upload(self,color):
        b=io.BytesIO();Image.new("RGB",(16,16),color).save(b,"PNG")
        return self.client.post(PATH,content=b.getvalue(),headers={"Origin":BASE,"Content-Type":"image/png"})
    def test_upload_private_replace_and_delete(self):
        self.assertEqual(self.upload("blue").status_code,200)
        first=self.client.get(PATH);self.assertEqual(first.status_code,200)
        self.assertEqual(first.headers["cache-control"],"no-store")
        self.assertTrue(self.client.get("/api/v1/auth/navbar").json()["has_avatar"])
        self.assertTrue(self.client.get("/api/v1/auth/workspace-profile").json()["has_avatar"])
        self.assertEqual(self.upload("red").status_code,200)
        self.assertNotEqual(self.client.get(PATH).content,first.content)
        self.client.cookies.set("ic_session","second")
        self.assertEqual(self.client.get(PATH).status_code,404)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(PATH).status_code,401)
        self.client.cookies.set("ic_session","first")
        self.assertEqual(self.client.delete(PATH,headers={"Origin":BASE}).status_code,200)
        self.assertEqual(self.client.get(PATH).status_code,404)
        self.assertFalse(self.client.get("/api/v1/auth/workspace-profile").json()["has_avatar"])
        self.app.state.workspace_media.cleanup(now=utcnow()+timedelta(minutes=20))
        self.assertFalse(self.s3.objects)
    def test_failed_replacement_keeps_previous_ref_and_cleans_orphan(self):
        self.assertEqual(self.upload("blue").status_code,200)
        previous=self.client.get(PATH).content
        self.s3.fail=True
        self.assertEqual(self.upload("red").status_code,503)
        self.assertEqual(self.client.get(PATH).content,previous)
        self.app.state.workspace_media.cleanup(now=utcnow()+timedelta(minutes=20))
        self.assertEqual(len(self.s3.objects),1)
    def test_bad_image_and_cross_origin_never_touch_storage(self):
        self.assertEqual(self.client.post(PATH,content=b"not an image",headers={"Origin":BASE,"Content-Type":"image/png"}).status_code,422)
        self.assertEqual(self.client.post(PATH,content=b"bad",headers={"Origin":"https://foreign.example","Content-Type":"image/png"}).status_code,403)
        self.assertFalse(self.s3.objects)

    def test_combined_signup_mail_and_storage_journey(self):
        from tests.test_staging_auth_delivery import FakeMailer
        mailer=FakeMailer()
        app=build_staging_product(self.factory,b"x"*32,BASE,mailer,["third@example.com"],
            google_provider=FixtureProvider(),guest_agents=None,media_store=StagingMediaStore(self.s3,"interviewcrest-staging-media"))
        auth="/api/v1/auth/"
        with TestClient(app,base_url=BASE,headers={"Origin":BASE}) as c:
            data={"email":"third@example.com","name":"Third Candidate","password":"valid fixture password"}
            r=c.post(auth+"register",json=data)
            self.assertEqual(r.status_code,202)
            self.assertNotIn("preview_code",r.json())
            self.assertTrue(app.state.mail_tick())
            code=mailer.sent[-1][2]
            self.assertEqual(c.post(auth+"verify",json={"email":data["email"],"challenge_id":r.json()["challenge_id"],"code":code}).status_code,200)
            self.assertTrue(app.state.mail_tick())
            self.assertEqual(mailer.sent[-1][0],"welcome")
            self.assertEqual(c.post(auth+"login",json={"email":data["email"],"password":data["password"]}).status_code,200)
            b=io.BytesIO();Image.new("RGB",(16,16),"green").save(b,"PNG")
            self.assertEqual(c.post(PATH,content=b.getvalue(),headers={"Content-Type":"image/png"}).status_code,200)
            self.assertEqual(c.get(PATH).status_code,200)
            self.assertTrue(c.get(auth+"navbar").json()["has_avatar"])

    def test_lifespan_runs_durable_media_cleanup(self):
        import threading
        from tests.test_staging_auth_delivery import FakeMailer
        app=build_staging_product(self.factory,b"x"*32,BASE,FakeMailer(),["first@example.com"],
            google_provider=FixtureProvider(),guest_agents=None,media_store=StagingMediaStore(self.s3,"interviewcrest-staging-media"),start_worker=True)
        tick=threading.Event()
        app.state.media_cleanup_tick=tick.set
        with TestClient(app,base_url=BASE):
            self.assertTrue(tick.wait(3),"Configured media maintenance did not run")
