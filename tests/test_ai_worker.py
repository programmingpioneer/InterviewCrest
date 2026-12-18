import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from sqlalchemy import select,func
from app.db.models import Base,User,Category,InterviewSession,InterviewTurn,AIQuestionJob,UsageLedger
from app.db.session import build_engine,build_session_factory
from app.core.config import Settings
from app.integrations.ai_provider import AIGateway
from app.modules.interviews.adaptive import create_adaptive,submit_adaptive_answer
from app.modules.interviews.ai_worker import QuestionWorker

class WorkerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.engine=build_engine(Settings("test","https://testserver","","sqlite:///"+(Path(self.tmp.name)/"test.sqlite").as_posix()))
        Base.metadata.create_all(self.engine);self.factory=build_session_factory(self.engine)
        with self.factory() as db:
            user=User(email="worker@example.invalid",name="Fixture",password_hash="unused")
            category=Category(name="Software Engineer",slug="software")
            db.add_all([user,category]);db.flush();self.uid=user.id;self.cid=category.id;db.commit()
        self.sid,self.jid=self.create()
    def tearDown(self):
        self.engine.dispose();self.tmp.cleanup()
    def create(self):
        with self.factory() as db:
            session=create_adaptive(db,self.uid,dict(category_id=self.cid,level="student",language="en",provider="fixture",model="offline"))
            job=db.scalar(select(AIQuestionJob).where(AIQuestionJob.session_id==session.id))
            ids=session.id,job.id;db.commit();return ids
    def worker(self,provider,**kwargs):
        return QuestionWorker(self.factory,AIGateway(provider,timeout=kwargs.pop("timeout",1)),provider="fixture",model=kwargs.pop("model","offline"),**kwargs)
    def state(self,jid):
        with self.factory() as db:return db.get(AIQuestionJob,jid).status
    def ledger(self):
        with self.factory() as db:return db.scalar(select(func.coalesce(func.sum(UsageLedger.units),0)))
    async def test_three_questions_and_no_db_connection_during_provider(self):
        outer=self
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1
                assert outer.engine.pool.checkedout()==0
                assert outer.ledger()==self.calls*2
                count=len(request["context"]["turns"])
                return json.dumps({"question":f"Explain example {count}."})
        provider=Provider();worker=self.worker(provider)
        jid=self.jid
        for seq in (0,2,4):
            self.assertEqual(await worker.run(jid),"published")
            self.assertEqual(await worker.run(jid),"published")
            with self.factory() as db:
                submit_adaptive_answer(db,self.sid,self.uid,{"sequence":seq,"answer":"Example response"})
                db.commit()
                if seq<4:
                    jid=db.scalar(select(AIQuestionJob.id).where(AIQuestionJob.session_id==self.sid,AIQuestionJob.sequence==seq+2))
        self.assertEqual(provider.calls,3)
        self.assertEqual(self.ledger(),6)
        with self.factory() as db:self.assertEqual(db.get(InterviewSession,self.sid).status,"submitted")
    async def test_duplicate_worker_and_quota(self):
        entered,release=asyncio.Event(),asyncio.Event()
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1;entered.set();await release.wait()
                return '{"question":"Explain your project."}'
        provider=Provider();worker=self.worker(provider,daily_units=2)
        task=asyncio.create_task(worker.run(self.jid));await entered.wait()
        try:self.assertEqual(await worker.run(self.jid),"running")
        finally:release.set()
        self.assertEqual(await task,"published")
        _,jid=self.create()
        self.assertEqual(await worker.run(jid),"quota_limited")
        self.assertEqual(self.state(jid),"queued")
        self.assertEqual(provider.calls,1)
        self.assertEqual(self.ledger(),2)
    async def test_invalid_output_and_configuration(self):
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1;return "invalid"
        p=Provider()
        self.assertEqual(await self.worker(p,model="other").run(self.jid),"configuration_mismatch")
        self.assertEqual(p.calls,0)
        worker=self.worker(p)
        self.assertEqual(await worker.run(self.jid),"failed")
        self.assertEqual(await worker.run(self.jid),"failed")
        self.assertEqual(p.calls,1)
    async def test_timeout_and_no_redispatch(self):
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1;await asyncio.sleep(10)
        p=Provider();worker=self.worker(p,timeout=.01)
        self.assertEqual(await worker.run(self.jid),"uncertain")
        self.assertEqual(await worker.run(self.jid),"uncertain")
        self.assertEqual(p.calls,1)
        self.assertEqual(self.ledger(),2)
    async def test_cancel_and_preserve_claim_state(self):
        entered=asyncio.Event()
        class Provider:
            async def generate(self,request):
                entered.set();await asyncio.sleep(10)
        worker=self.worker(Provider());task=asyncio.create_task(worker.run(self.jid));await entered.wait();task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task
        self.assertEqual(self.state(self.jid),"uncertain")
    async def test_ready_recovery_without_provider(self):
        from app.modules.interviews.ai_jobs import claim_question,finish_question
        class Provider:
            async def generate(self,request):
                raise AssertionError("Must not dispatch")
        with self.factory() as db:
            token=claim_question(db,self.jid);db.commit()
            finish_question(db,self.jid,token,{"question":"Explain your project."});db.commit()
        self.assertEqual(await self.worker(Provider()).run(self.jid),"published")
        with self.factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(InterviewTurn)),1)
