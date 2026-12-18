import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from sqlalchemy import select, update
from app.db.models import Base, User, Category, InterviewSession, InterviewTurn, AIQuestionJob, AdaptiveInterview, utcnow
from app.db.session import build_engine, build_session_factory
from app.core.config import Settings
from app.modules.interviews.ai_jobs import (reserve_question, claim_question,
    load_claimed_context, finish_question, fail_question, expire_claims)

class AIJobTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.engine=build_engine(Settings("test","https://testserver","","sqlite:///"+(Path(self.tmp.name)/"test.sqlite").as_posix()))
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)
        with self.factory() as db:
            a=User(email="a@example.invalid",name="A",password_hash="unused")
            b=User(email="b@example.invalid",name="B",password_hash="unused")
            c=Category(name="Software Engineer",slug="software")
            db.add_all([a,b,c]);db.flush()
            s=InterviewSession(user_id=a.id,category_id=c.id,status="created",level="student",language="en")
            db.add(s);db.flush();self.a,self.b,self.sid=a.id,b.id,s.id;db.add(AdaptiveInterview(session_id=s.id,provider="fixture",model="offline"));db.commit()
    def tearDown(self):
        self.engine.dispose();self.tmp.cleanup()
    def reserve(self):
        with self.factory() as db:
            job=reserve_question(db,self.sid,self.a,provider="fixture",model="offline")
            jid=job.id;db.commit();return jid
    def claim(self,jid):
        with self.factory() as db:
            token=claim_question(db,jid);db.commit();return token
    def test_reservation_replay_and_owner(self):
        jid=self.reserve()
        self.assertEqual(self.reserve(),jid)
        with self.factory() as db:
            with self.assertRaises(LookupError):
                reserve_question(db,self.sid,self.b,provider="fixture",model="offline")
            with self.assertRaises(ValueError):
                reserve_question(db,self.sid,self.a,provider="fixture",model="different")
    def test_concurrent_claim_and_commit_ready(self):
        jid=self.reserve()
        with ThreadPoolExecutor(max_workers=2) as pool:
            tokens=list(pool.map(self.claim,[jid,jid]))
        self.assertEqual(sum(t is not None for t in tokens),1)
        token=next(t for t in tokens if t)
        with self.factory() as db:
            ctx=load_claimed_context(db,jid,token)
            self.assertEqual(ctx.role,"Software Engineer")
            with self.assertRaises(LookupError):load_claimed_context(db,jid,"wrong")
            finish_question(db,jid,token,{"question":"Explain your project."});db.commit()
        with self.factory() as db:
            job=db.get(AIQuestionJob,jid)
            self.assertEqual((job.status,job.question),("ready","Explain your project."))
            self.assertIsNone(job.claim_token)
            self.assertIsNone(claim_question(db,jid))
            self.assertEqual(db.get(InterviewSession,self.sid).status,"created")
            self.assertIsNone(db.scalar(select(InterviewTurn)))
    def test_context_change_rejects_completion(self):
        jid=self.reserve();token=self.claim(jid)
        with self.factory() as db:
            db.get(InterviewSession,self.sid).level="senior";db.commit()
        with self.factory() as db:
            with self.assertRaises(ValueError):
                finish_question(db,jid,token,{"question":"Explain your project."})
            self.assertTrue(fail_question(db,jid,token));db.commit()
        self.assertIsNone(self.claim(jid))
    def test_expired_claim_fenced(self):
        jid=self.reserve();token=self.claim(jid)
        with self.factory() as db:
            db.execute(update(AIQuestionJob).where(AIQuestionJob.id==jid).values(claimed_at=utcnow()-timedelta(seconds=180)))
            db.commit()
        with self.factory() as db:
            self.assertEqual(expire_claims(db),1);db.commit()
            self.assertEqual(db.get(AIQuestionJob,jid).status,"uncertain")
            with self.assertRaises(LookupError):
                finish_question(db,jid,token,{"question":"Explain your project."})
        self.assertIsNone(self.claim(jid))
    def test_adaptive_context_and_duplicate_output(self):
        with self.factory() as db:
            db.get(InterviewSession,self.sid).status="in_progress"
            db.add_all([InterviewTurn(session_id=self.sid,sequence=0,speaker="ai",content="Explain a project."),
                        InterviewTurn(session_id=self.sid,sequence=1,speaker="candidate",content="I built a website.")])
            db.commit()
        jid=self.reserve();token=self.claim(jid)
        with self.factory() as db:
            ctx=load_claimed_context(db,jid,token)
            self.assertEqual(ctx.turns[-1].content,"I built a website.")
            with self.assertRaises(ValueError):
                finish_question(db,jid,token,{"question":"Explain a project."})
            finish_question(db,jid,token,{"question":"How did you test the website?"});db.rollback()
            self.assertEqual(db.get(AIQuestionJob,jid).status,"running")
            finish_question(db,jid,token,{"question":"How did you test the website?"});db.commit()
