import unittest
from datetime import timedelta
from sqlalchemy import create_engine,select
from sqlalchemy.orm import sessionmaker
from app.db.models import Base,User,OTPChallenge,MailOutboxJob,utcnow
from app.modules.auth.mail_outbox import issue_mail_challenge,claim_mail,finish_mail,process_one
from app.modules.auth.otp import verify_handle,challenge_handle
from app.integrations.staging_mail import MailDeliveryError

class MailOutboxTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine("sqlite:///:memory:")
        self.addCleanup(self.engine.dispose);Base.metadata.create_all(self.engine)
        self.factory=sessionmaker(self.engine,expire_on_commit=False)
        self.secret=bytes(range(32))
        # Current real timestamps for existing verification services.
        self.now=utcnow()
        with self.factory.begin() as db:
            user=User(email="candidate@example.com",name="Candidate",password_hash="fixture",role="candidate")
            db.add(user);db.flush();self.user=user.id

    def issue(self,purpose="verify"):
        with self.factory.begin() as db:return issue_mail_challenge(db,self.user,purpose,self.secret,now=self.now)

    def test_atomic_issue_and_worker_regenerates_valid_otp(self):
        cid=self.issue()
        with self.factory() as db:
            job=db.scalar(select(MailOutboxJob))
            self.assertEqual(job.challenge_id,cid)
            self.assertEqual(job.status,"pending")
            self.assertFalse(hasattr(job,"code"))
        claimed=claim_mail(self.factory,self.secret,now=self.now)
        self.assertEqual(claimed.purpose,"verification")
        self.assertEqual(claimed.recipient,"candidate@example.com")
        self.assertRegex(claimed.value,r"^[0-9]{6}$")
        self.assertNotIn(claimed.value,repr(claimed))
        with self.factory.begin() as db:
            self.assertTrue(verify_handle(db,self.user,challenge_handle(self.secret,self.user,cid),claimed.value,self.secret))
        self.assertTrue(finish_mail(self.factory,claimed,accepted_id="fixture-accepted",now=self.now))

    def test_retry_same_id_and_value_and_no_duplicate_active_lease(self):
        self.issue()
        a=claim_mail(self.factory,self.secret,now=self.now)
        self.assertIsNone(claim_mail(self.factory,self.secret,now=self.now))
        self.assertTrue(finish_mail(self.factory,a,retryable=True,now=self.now))
        self.assertIsNone(claim_mail(self.factory,self.secret,now=self.now))
        b=claim_mail(self.factory,self.secret,now=self.now+timedelta(seconds=11))
        self.assertEqual((a.job_id,a.value),(b.job_id,b.value))
        self.assertNotEqual(a.lease_token,b.lease_token)
        self.assertFalse(finish_mail(self.factory,a,accepted_id="stale",now=self.now+timedelta(seconds=12)))
        self.assertTrue(finish_mail(self.factory,b,accepted_id="ok",now=self.now+timedelta(seconds=12)))
        self.assertIsNone(claim_mail(self.factory,self.secret,now=self.now+timedelta(seconds=13)))

    def test_superseded_or_expired_challenge_not_delivered(self):
        first=self.issue();second=self.issue()
        claimed=claim_mail(self.factory,self.secret,now=self.now)
        self.assertEqual(claimed.challenge_id,second)
        self.assertNotEqual(claimed.challenge_id,first)
        self.assertIsNone(claim_mail(self.factory,self.secret,now=self.now+timedelta(minutes=11)))

    def test_secret_rotation_fails_closed(self):
        self.issue()
        self.assertIsNone(claim_mail(self.factory,b"x"*32,now=self.now))

    def test_password_reset_worker_value_matches_digest(self):
        from app.modules.auth.security import token_digest
        with self.factory.begin() as db:db.get(User,self.user).verified_at=self.now
        cid=self.issue("password_reset")
        work=claim_mail(self.factory,self.secret,now=self.now)
        self.assertEqual(work.purpose,"password_reset")
        with self.factory() as db:self.assertEqual(db.get(OTPChallenge,cid).digest,token_digest(work.value))
        self.assertGreater(len(work.value),32)

    def test_provider_failure_retries_then_stops(self):
        self.issue()
        class FailingMailer:
            def send(self,*args):raise MailDeliveryError(retryable=True)
        for delay in (0,11,42):
            self.assertTrue(process_one(self.factory,self.secret,FailingMailer(),now=self.now+timedelta(seconds=delay)))
        self.assertIsNone(claim_mail(self.factory,self.secret,now=self.now+timedelta(seconds=100)))
        with self.factory() as db:
            job=db.scalar(select(MailOutboxJob))
            self.assertEqual(job.status,"failed")
            self.assertEqual(job.attempts,3)

    def test_reap_expired_and_abandoned_jobs_preserves_sent(self):
        from app.modules.auth.mail_outbox import reap_mail_jobs
        first=self.issue()
        work=claim_mail(self.factory,self.secret,now=self.now)
        finish_mail(self.factory,work,accepted_id="fixture",now=self.now)
        self.issue()
        self.assertEqual(reap_mail_jobs(self.factory,now=self.now+timedelta(minutes=11)),1)
        with self.factory() as db:
            statuses=sorted(db.scalars(select(MailOutboxJob.status)).all())
            self.assertEqual(statuses,["cancelled","sent"])

    def test_abandoned_lease_can_be_reclaimed_but_stale_worker_cannot_finish(self):
        self.issue()
        a=claim_mail(self.factory,self.secret,now=self.now)
        b=claim_mail(self.factory,self.secret,now=self.now+timedelta(seconds=46))
        self.assertEqual((a.job_id,a.value),(b.job_id,b.value))
        self.assertFalse(finish_mail(self.factory,a,accepted_id="stale",now=self.now+timedelta(seconds=46)))
        self.assertTrue(finish_mail(self.factory,b,accepted_id="ok",now=self.now+timedelta(seconds=46)))

    def test_uncommitted_challenge_and_outbox_rollback_together(self):
        with self.factory() as db:
            issue_mail_challenge(db,self.user,"verify",self.secret,now=self.now)
            db.rollback()
        with self.factory() as db:
            self.assertIsNone(db.scalar(select(OTPChallenge)))
            self.assertIsNone(db.scalar(select(MailOutboxJob)))
