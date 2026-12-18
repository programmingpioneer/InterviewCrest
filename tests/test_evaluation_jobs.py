import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from sqlalchemy import select,update,func
from app.db.models import Base,User,Category,InterviewSession,InterviewTurn,AdaptiveInterview,AIEvaluationJob,Evaluation,utcnow
from app.db.session import build_engine,build_session_factory
from app.core.config import Settings
from app.modules.evaluation.jobs import reserve_evaluation,claim_evaluation,load_evaluation_context,finish_evaluation,fail_evaluation,expire_evaluation
from app.modules.evaluation.service import save_report

def report():
    return {"rubric":"general-practice-v1","overall":70,"communication":65,"technical":None,
        "strengths":["Clear examples"],"improvements":["Add detail"],"next_steps":["Practice"],
        "answers":[{"sequence":i,"evidence":f"Example {i}","feedback":"Add detail"} for i in (1,3,5)]}

class EvaluationJobsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.engine=build_engine(Settings("test","https://testserver","","sqlite:///"+(Path(self.tmp.name)/"test.sqlite").as_posix()))
        Base.metadata.create_all(self.engine);self.factory=build_session_factory(self.engine)
        with self.factory() as db:
            a=User(email="a@example.invalid",name="A",password_hash="unused")
            b=User(email="b@example.invalid",name="B",password_hash="unused")
            c=Category(name="Software Engineer",slug="software")
            db.add_all([a,b,c]);db.flush()
            s=InterviewSession(user_id=a.id,category_id=c.id,status="submitted",level="student",language="en")
            db.add(s);db.flush();self.a,self.b,self.sid=a.id,b.id,s.id
            db.add(AdaptiveInterview(session_id=s.id,provider="fixture",model="offline"))
            db.add_all([InterviewTurn(session_id=s.id,sequence=i,speaker="ai" if i%2==0 else "candidate",content=f"Example {i}") for i in range(6)])
            db.commit()
    def tearDown(self):
        self.engine.dispose();self.tmp.cleanup()
    def reserve(self):
        with self.factory() as db:
            job=reserve_evaluation(db,self.sid,self.a);db.commit();return job.session_id
    def claim(self,_=None):
        with self.factory() as db:
            token=claim_evaluation(db,self.sid);db.commit();return token
    def test_owner_replay_and_legacy_isolation(self):
        self.assertEqual(self.reserve(),self.reserve())
        with self.factory() as db:
            with self.assertRaises(LookupError):reserve_evaluation(db,self.sid,self.b)
            with self.assertRaises(ValueError):save_report(db,self.sid,self.a,report())
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,"queued")
    def test_claim_and_atomic_report(self):
        self.reserve()
        with ThreadPoolExecutor(max_workers=2) as pool:tokens=list(pool.map(self.claim,[0,1]))
        self.assertEqual(sum(t is not None for t in tokens),1)
        token=next(t for t in tokens if t)
        with self.factory() as db:
            self.assertEqual(len(load_evaluation_context(db,self.sid,token).turns),6)
            with self.assertRaises(LookupError):load_evaluation_context(db,self.sid,"wrong")
            finish_evaluation(db,self.sid,token,report());db.rollback()
            self.assertEqual(db.get(InterviewSession,self.sid).status,"evaluating")
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,"running")
            self.assertIsNone(db.scalar(select(Evaluation)))
            finish_evaluation(db,self.sid,token,report());db.commit()
            self.assertEqual(db.get(InterviewSession,self.sid).status,"completed")
            job=db.get(AIEvaluationJob,self.sid)
            self.assertEqual((job.status,job.provider,job.model,job.rubric),("completed","fixture","offline","general-practice-v1"))
            self.assertIsNone(job.claim_token)
            self.assertEqual(db.scalar(select(func.count()).select_from(Evaluation)),1)
        self.assertIsNone(self.claim())
    def test_forged_evidence_rolls_back(self):
        self.reserve();token=self.claim()
        bad=report();bad["answers"][0]["evidence"]="Not present"
        with self.factory() as db:
            with self.assertRaises(ValueError):finish_evaluation(db,self.sid,token,bad)
            db.rollback()
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,"running")
            self.assertIsNone(db.scalar(select(Evaluation)))
            self.assertTrue(fail_evaluation(db,self.sid,token,uncertain=False));db.commit()
            self.assertEqual(db.get(InterviewSession,self.sid).status,"evaluation_failed")
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,"failed")
        self.assertIsNone(self.claim())
    def test_changed_transcript_rejected(self):
        self.reserve();token=self.claim()
        with self.factory() as db:
            db.execute(update(InterviewTurn).where(InterviewTurn.session_id==self.sid,InterviewTurn.sequence==1).values(content="Changed"))
            db.commit()
            with self.assertRaises(ValueError):finish_evaluation(db,self.sid,token,report())
            db.rollback()
            self.assertIsNone(db.scalar(select(Evaluation)))
    def test_expiry_fences_late_result(self):
        self.reserve();token=self.claim()
        with self.factory() as db:
            db.execute(update(AIEvaluationJob).where(AIEvaluationJob.session_id==self.sid).values(claimed_at=utcnow()-timedelta(seconds=180)))
            db.commit()
            self.assertTrue(expire_evaluation(db,self.sid));db.commit()
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,"uncertain")
            self.assertEqual(db.get(InterviewSession,self.sid).status,"evaluation_failed")
            with self.assertRaises(LookupError):finish_evaluation(db,self.sid,token,report())
        self.assertIsNone(self.claim())
    def test_incomplete_transcript_no_reservation(self):
        with self.factory() as db:
            t=db.scalar(select(InterviewTurn).where(InterviewTurn.session_id==self.sid,InterviewTurn.sequence==5))
            db.delete(t);db.commit()
            with self.assertRaises(ValueError):reserve_evaluation(db,self.sid,self.a)
            self.assertIsNone(db.get(AIEvaluationJob,self.sid))
