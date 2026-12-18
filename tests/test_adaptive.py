import tempfile
import unittest
from pathlib import Path
from sqlalchemy import select, func
from app.db.models import Base, User, Category, InterviewSession, InterviewTurn, AIQuestionJob, AdaptiveInterview
from app.db.session import build_engine, build_session_factory
from app.core.config import Settings
from app.modules.interviews.adaptive import create_adaptive, submit_adaptive_answer, publish_question
from app.modules.interviews.ai_jobs import claim_question, finish_question, reserve_question

class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.engine=build_engine(Settings("test","https://testserver","","sqlite:///"+(Path(self.tmp.name)/"test.sqlite").as_posix()))
        Base.metadata.create_all(self.engine);self.factory=build_session_factory(self.engine)
        with self.factory() as db:
            a=User(email="a@example.invalid",name="A",password_hash="unused")
            b=User(email="b@example.invalid",name="B",password_hash="unused")
            c=Category(name="Software Engineer",slug="software")
            db.add_all([a,b,c]);db.flush();self.a,self.b,self.cid=a.id,b.id,c.id
            s=create_adaptive(db,self.a,dict(category_id=self.cid,level="student",language="en",provider="fixture",model="offline"))
            self.sid=s.id
            old=InterviewSession(user_id=self.a,category_id=self.cid,level="student",language="en")
            db.add(old);db.flush();self.old=old.id;db.commit()
    def tearDown(self):
        self.engine.dispose();self.tmp.cleanup()
    def ready(self,seq):
        with self.factory() as db:
            job=db.scalar(select(AIQuestionJob).where(AIQuestionJob.session_id==self.sid,AIQuestionJob.sequence==seq))
            jid=job.id;token=claim_question(db,jid);db.commit()
        with self.factory() as db:
            finish_question(db,jid,token,{"question":f"Explain example {seq}."});db.commit()
        return jid
    def test_full_lifecycle_and_replay(self):
        for seq in (0,2,4):
            jid=self.ready(seq)
            with self.factory() as db:
                with self.assertRaises(LookupError):publish_question(db,self.sid,self.b,jid)
                turn=publish_question(db,self.sid,self.a,jid);tid=turn.id;db.commit()
                self.assertEqual(publish_question(db,self.sid,self.a,jid).id,tid)
                data={"sequence":seq,"answer":f"Candidate response {seq}"}
                submit_adaptive_answer(db,self.sid,self.a,data);db.commit()
                submit_adaptive_answer(db,self.sid,self.a,data);db.commit()
                with self.assertRaises(ValueError):submit_adaptive_answer(db,self.sid,self.a,dict(data,answer="different"))
        with self.factory() as db:
            self.assertEqual(db.get(InterviewSession,self.sid).status,"submitted")
            self.assertEqual(db.scalar(select(func.count()).select_from(InterviewTurn).where(InterviewTurn.session_id==self.sid)),6)
            self.assertEqual(db.scalar(select(func.count()).select_from(AIQuestionJob)),3)
    def test_atomic_answer_and_job_rollback(self):
        jid=self.ready(0)
        with self.factory() as db:
            publish_question(db,self.sid,self.a,jid);db.commit()
            submit_adaptive_answer(db,self.sid,self.a,{"sequence":0,"answer":"Example response"})
            db.rollback()
            self.assertEqual(db.scalar(select(func.count()).select_from(AIQuestionJob)),1)
            self.assertEqual(db.scalar(select(func.count()).select_from(InterviewTurn)),1)
    def test_atomic_publication_rollback(self):
        jid=self.ready(0)
        with self.factory() as db:
            publish_question(db,self.sid,self.a,jid);db.rollback()
            self.assertEqual(db.get(InterviewSession,self.sid).status,"created")
            self.assertIsNone(db.scalar(select(InterviewTurn)))
            self.assertEqual(db.get(AIQuestionJob,jid).status,"ready")
    def test_mode_isolation(self):
        with self.factory() as db:
            with self.assertRaises(ValueError):reserve_question(db,self.old,self.a,provider="fixture",model="offline")
            with self.assertRaises(ValueError):submit_adaptive_answer(db,self.old,self.a,{"sequence":0,"answer":"Example"})
            with self.assertRaises(ValueError):submit_adaptive_answer(db,self.sid,self.a,{"sequence":0,"answer":"Too early"})
    def test_context_mismatch_before_publish(self):
        jid=self.ready(0)
        with self.factory() as db:
            db.get(InterviewSession,self.sid).level="senior";db.commit()
            with self.assertRaises(ValueError):publish_question(db,self.sid,self.a,jid)
            self.assertIsNone(db.scalar(select(InterviewTurn)))

    def test_legacy_routes_reject_adaptive(self):
        from fastapi import HTTPException
        from app.modules.interviews.router import start, answer, AnswerInput
        with self.factory() as db:
            user=db.get(User,self.a)
            for operation,args in ((start,(self.sid,)),(answer,(self.sid,AnswerInput(sequence=0,answer="Example")))):
                with self.assertRaises(HTTPException) as error:
                    operation(*args,user=user,db=db)
                self.assertEqual(error.exception.status_code,409)
            self.assertIsNone(db.scalar(select(InterviewTurn)))

    def test_final_answer_evaluation_reservation_rollback(self):
        from unittest.mock import patch
        from app.db.models import AIEvaluationJob
        for seq in (0,2,4):
            jid=self.ready(seq)
            with self.factory() as db:
                publish_question(db,self.sid,self.a,jid);db.commit()
                if seq<4:
                    submit_adaptive_answer(db,self.sid,self.a,{"sequence":seq,"answer":"Example response"});db.commit()
        with self.factory() as db:
            with patch("app.modules.interviews.adaptive.reserve_evaluation",side_effect=ValueError("reservation failed")):
                with self.assertRaises(ValueError):
                    submit_adaptive_answer(db,self.sid,self.a,{"sequence":4,"answer":"Final response"})
            db.rollback()
            self.assertEqual(db.get(InterviewSession,self.sid).status,"in_progress")
            self.assertIsNone(db.get(AIEvaluationJob,self.sid))
            self.assertEqual(db.scalar(select(func.count()).select_from(InterviewTurn)),5)
            submit_adaptive_answer(db,self.sid,self.a,{"sequence":4,"answer":"Final response"});db.commit()
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,"queued")
