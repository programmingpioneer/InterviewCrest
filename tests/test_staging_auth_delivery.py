import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from app.core.config import Settings
from app.db.session import build_engine, build_session_factory
from app.db.models import Base, User, MailOutboxJob, utcnow


class FakeMailer:
    def __init__(self):
        self.sent=[]
    def send(self,purpose,recipient,value,job_id):
        self.sent.append((purpose,recipient,value,job_id))
        return "fixture-" + job_id


class StagingDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine=build_engine(Settings("test","https://stage.example.com","","sqlite:///"+Path(self.temp.name,"db.sqlite").as_posix()))
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)
        self.secret=bytes(range(32))
        self.mailer=FakeMailer()

    def app(self):
        from app.staging_auth import build_staging_auth
        return build_staging_auth(self.factory,self.secret,"https://stage.example.com",self.mailer,["candidate@example.com"])

    def test_end_to_end_queued_otp_welcome_reset_deletion(self):
        from app.modules.auth.mail_worker import drain_one
        from app.db.models import WelcomeMailJob
        app=self.app()
        prefix="/api/v1/auth/"
        headers={"Origin":"https://stage.example.com"}
        def tick():
            return drain_one(self.factory,self.secret,self.mailer)
        with TestClient(app,base_url="https://stage.example.com",headers=headers) as c:
            data={"email":"candidate@example.com","name":"Candidate","password":"long fixture password"}
            r=c.post(prefix+"register",json=data)
            self.assertEqual(r.status_code,202,r.text)
            self.assertNotIn("preview_code",r.json())
            handle=r.json()["challenge_id"]
            self.assertEqual(self.mailer.sent,[])
            self.assertTrue(tick())
            self.assertEqual(self.mailer.sent[-1][0],"verification")
            otp=self.mailer.sent[-1][2]
            self.assertNotIn(otp,r.text)
            self.assertEqual(c.post(prefix+"verify",json={"email":data["email"],"challenge_id":handle,"code":otp}).status_code,200)
            self.assertEqual(len(self.mailer.sent),1)
            self.assertEqual(c.post(prefix+"verify",json={"email":data["email"],"challenge_id":handle,"code":otp}).status_code,400)
            self.assertTrue(tick())
            self.assertEqual(self.mailer.sent[-1][0],"welcome")
            self.assertFalse(tick())
            self.assertEqual(c.post(prefix+"forgot",json={"email":data["email"]}).status_code,202)
            self.assertTrue(tick())
            self.assertEqual(self.mailer.sent[-1][0],"password_reset")
            token=self.mailer.sent[-1][2]
            self.assertEqual(c.post(prefix+"reset",json={"email":data["email"],"token":token,"password":"changed fixture password"}).status_code,200)
            self.assertEqual(c.post(prefix+"login",json={"email":data["email"],"password":"changed fixture password"}).status_code,200)
            deletion=c.post(prefix+"deletion/request-code")
            self.assertEqual(deletion.status_code,202,deletion.text)
            self.assertEqual(deletion.json()["delivery"],"queued")
            self.assertTrue(tick())
            self.assertEqual(self.mailer.sent[-1][0],"account_deletion")
            self.assertEqual(c.post(prefix+"deletion/confirm",json={"challenge_id":deletion.json()["challenge_id"],"code":self.mailer.sent[-1][2],"confirmation":"DELETE"}).status_code,202)
            self.assertFalse(tick())
            with self.factory() as db:
                self.assertEqual(db.scalar(select(func.count()).select_from(User)),1)
                self.assertEqual(db.scalar(select(func.count()).select_from(WelcomeMailJob)),1)
                self.assertEqual(db.scalar(select(WelcomeMailJob.status)),"sent")

    def test_non_allowlisted_registration_is_generic_without_database_write(self):
        with TestClient(self.app(),base_url="https://stage.example.com",headers={"Origin":"https://stage.example.com"}) as c:
            r=c.post("/api/v1/auth/register",json={"name":"Outside","email":"outside@example.com","password":"long fixture password"})
            self.assertEqual(r.status_code,202)
            self.assertNotIn("preview_code",r.json())
        with self.factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(User)),0)
            self.assertEqual(db.scalar(select(func.count()).select_from(MailOutboxJob)),0)

    def test_cross_origin_rejected_and_docs_disabled(self):
        with TestClient(self.app(),base_url="https://stage.example.com") as c:
            self.assertEqual(c.get("/docs").status_code,404)
            r=c.post("/api/v1/auth/register",json={"name":"Candidate","email":"candidate@example.com","password":"long fixture password"},headers={"Origin":"https://wrong.example.com"})
            self.assertEqual(r.status_code,403)

    def test_welcome_reclaim_retry_and_one_event(self):
        from app.modules.auth.mail_worker import queue_welcome,claim_welcome,finish_welcome
        from app.db.models import WelcomeMailJob
        now=utcnow()
        with self.factory.begin() as db:
            u=User(name="Candidate",email="candidate@example.com",password_hash="fixture",role="candidate",verified_at=now)
            db.add(u);db.flush()
            queue_welcome(db,u.id,now=now)
            queue_welcome(db,u.id,now=now)
        a=claim_welcome(self.factory,now=now)
        self.assertIsNotNone(a)
        self.assertIsNone(claim_welcome(self.factory,now=now))
        b=claim_welcome(self.factory,now=now+timedelta(seconds=46))
        self.assertEqual(a.job_id,b.job_id)
        self.assertFalse(finish_welcome(self.factory,a,accepted_id="stale",now=now+timedelta(seconds=46)))
        self.assertTrue(finish_welcome(self.factory,b,accepted_id="ok",now=now+timedelta(seconds=46)))
        self.assertIsNone(claim_welcome(self.factory,now=now+timedelta(seconds=47)))
        with self.factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(WelcomeMailJob)),1)

    def test_lifespan_worker_automatically_delivers_queued_messages(self):
        import time
        from app.staging_auth import build_staging_auth
        app=build_staging_auth(self.factory,self.secret,"https://stage.example.com",self.mailer,["candidate@example.com"],start_worker=True)
        prefix="/api/v1/auth/"
        def wait_for(count):
            deadline=time.monotonic()+8
            while len(self.mailer.sent)<count and time.monotonic()<deadline:
                time.sleep(0.05)
            self.assertEqual(len(self.mailer.sent),count)
        with TestClient(app,base_url="https://stage.example.com",headers={"Origin":"https://stage.example.com"}) as c:
            r=c.post(prefix+"register",json={"name":"Candidate","email":"candidate@example.com","password":"long fixture password"})
            self.assertEqual(r.status_code,202)
            wait_for(1)
            self.assertEqual(self.mailer.sent[0][0],"verification")
            v=c.post(prefix+"verify",json={"email":"candidate@example.com","challenge_id":r.json()["challenge_id"],"code":self.mailer.sent[0][2]})
            self.assertEqual(v.status_code,200)
            wait_for(2)
            self.assertEqual(self.mailer.sent[1][0],"welcome")

    def test_worker_budget_fails_closed_before_provider(self):
        from app.staging_auth import BudgetedMailer
        from app.core.shared_rate_limit import SharedRateLimiter
        from app.integrations.staging_mail import MailDeliveryError
        limiter=SharedRateLimiter(self.factory,self.secret,"quota-fixture")
        budgeted=BudgetedMailer(self.mailer,limiter)
        for i in range(30):budgeted.send("welcome","candidate@example.com","",str(i))
        with self.assertRaises(MailDeliveryError):
            budgeted.send("welcome","candidate@example.com","","blocked")
        self.assertEqual(len(self.mailer.sent),30)
