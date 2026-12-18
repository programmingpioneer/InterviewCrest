import asyncio
import json
import unittest
from sqlalchemy import select,func
from app.db.models import AIEvaluationJob, Evaluation, InterviewSession, UsageLedger
from app.integrations.ai_provider import AIGateway
from app.modules.evaluation.worker import EvaluationWorker
import test_evaluation_jobs as fixtures

class EvaluationWorkerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case=fixtures.EvaluationJobsTests()
        self.case.setUp()
        self.case.reserve()
        self.factory=self.case.factory
        self.sid=self.case.sid
    def tearDown(self):self.case.tearDown()
    def worker(self,provider,**kwargs):
        return EvaluationWorker(self.factory,AIGateway(provider,timeout=kwargs.pop("timeout",1)),
            provider="fixture",model=kwargs.pop("model","offline"),**kwargs)
    def check(self,job_state,session_state,report_count,units):
        with self.factory() as db:
            self.assertEqual(db.get(AIEvaluationJob,self.sid).status,job_state)
            self.assertEqual(db.get(InterviewSession,self.sid).status,session_state)
            self.assertEqual(db.scalar(select(func.count()).select_from(Evaluation)),report_count)
            self.assertEqual(db.scalar(select(func.coalesce(func.sum(UsageLedger.units),0))),units)
    async def test_success_duplicate_and_closed_connection(self):
        outer=self
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1
                assert outer.case.engine.pool.checkedout()==0
                outer.check("running","evaluating",0,2)
                assert request["operation"]=="evaluation"
                assert len(request["context"]["turns"])==6
                return json.dumps(fixtures.report())
        provider=Provider();worker=self.worker(provider)
        self.assertEqual(await worker.run(self.sid),"completed")
        self.assertEqual(await worker.run(self.sid),"completed")
        self.assertEqual(provider.calls,1)
        self.check("completed","completed",1,2)
    async def test_shared_quota_and_configuration(self):
        class Provider:
            async def generate(self,request):raise AssertionError("Must not dispatch")
        with self.factory() as db:
            db.add(UsageLedger(user_id=self.case.a,operation_key="ai:question:fixture",units=2))
            db.commit()
        self.assertEqual(await self.worker(Provider(),model="other").run(self.sid),"configuration_mismatch")
        self.assertEqual(await self.worker(Provider(),daily_units=2).run(self.sid),"quota_limited")
        self.check("queued","submitted",0,2)
    async def test_forged_evidence(self):
        class Provider:
            async def generate(self,request):
                raw=fixtures.report();raw["answers"][0]["evidence"]="Not present"
                return json.dumps(raw)
        worker=self.worker(Provider())
        self.assertEqual(await worker.run(self.sid),"failed")
        self.assertEqual(await worker.run(self.sid),"failed")
        self.check("failed","evaluation_failed",0,2)
    async def test_timeout_no_redispatch(self):
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1;await asyncio.sleep(10)
        provider=Provider();worker=self.worker(provider,timeout=.01)
        self.assertEqual(await worker.run(self.sid),"uncertain")
        self.assertEqual(await worker.run(self.sid),"uncertain")
        self.assertEqual(provider.calls,1)
        self.check("uncertain","evaluation_failed",0,2)
    async def test_duplicate_running_and_cancellation(self):
        entered=asyncio.Event()
        class Provider:
            calls=0
            async def generate(self,request):
                self.calls+=1;entered.set();await asyncio.sleep(10)
        provider=Provider();worker=self.worker(provider)
        task=asyncio.create_task(worker.run(self.sid))
        await entered.wait()
        try:self.assertEqual(await worker.run(self.sid),"running")
        finally:task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task
        self.assertEqual(provider.calls,1)
        self.check("uncertain","evaluation_failed",0,2)
