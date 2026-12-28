import asyncio
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from sqlalchemy import select,func
from fastapi.testclient import TestClient
from app.db.models import Base,User,Category,AIQuestionJob,InterviewSession,AIEvaluationJob,utcnow
from app.db.session import build_engine
from app.core.config import Settings
from app.connected_web import create_connected_app
from app.modules.auth.service import issue_session
from app.integrations.ai_provider import AIGateway
from app.modules.interviews.ai_worker import QuestionWorker

class AdaptiveAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        path=Path(self.tmp.name)/"test.sqlite"
        engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
        Base.metadata.create_all(engine);engine.dispose()
        self.app=create_connected_app(path,"https://testserver",enable_adaptive_fixture=True)
        self.client=TestClient(self.app,base_url="https://testserver")
        with self.app.state.session_factory() as db:
            a=User(email="a@example.invalid",name="A",password_hash="unused",verified_at=utcnow())
            b=User(email="b@example.invalid",name="B",password_hash="unused",verified_at=utcnow())
            c=Category(name="Engineering",slug="engineering")
            db.add_all([a,b,c]);db.flush();self.cid=c.id
            self.a=issue_session(db,a);self.b=issue_session(db,b);db.commit()
        self.client.cookies.set("ic_session",self.a)
        self.headers={"Origin":"https://testserver","Idempotency-Key":str(uuid4())}
        self.data={"category_id":self.cid,"level":"student","language":"en"}
        self.url="/api/v1/adaptive-interviews"
    def tearDown(self):
        self.client.close();self.app.state.engine.dispose();self.tmp.cleanup()
    def create(self):
        r=self.client.post(self.url,json=self.data,headers=self.headers)
        self.assertEqual(r.status_code,201,r.text)
        return r.json()["id"]
    def test_disabled_by_default_and_no_provider_override(self):
        self.app.state.adaptive_fixture_enabled=False
        self.assertEqual(self.client.post(self.url,json=self.data,headers=self.headers).status_code,503)
        self.assertEqual(self.client.get("/interview/setup",follow_redirects=False).headers["location"],"/guest/setup")
        self.app.state.adaptive_fixture_enabled=True
        self.assertEqual(self.client.post(self.url,json=dict(self.data,provider="other"),headers=self.headers).status_code,422)
        self.assertEqual(self.client.post(self.url,json=dict(self.data,language="ur"),headers=self.headers).status_code,422)
    def test_idempotency_and_private_state(self):
        sid=self.create();self.assertEqual(self.create(),sid)
        self.assertEqual(self.client.post(self.url,json=dict(self.data,level="senior"),headers=self.headers).status_code,409)
        r=self.client.get(f"{self.url}/{sid}/turns")
        self.assertEqual(r.json(),{"status":"created","turns":[],"question_state":"queued"})
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertIn('data-engine="adaptive"',self.client.get(f"/interview/room/{sid}").text)
        self.assertEqual(self.client.post(f"/api/v1/interviews/{sid}/start",headers=self.headers).status_code,409)
        self.client.cookies.set("ic_session",self.b)
        self.assertEqual(self.client.get(f"{self.url}/{sid}/turns").status_code,404)
        self.assertEqual(self.client.post(f"{self.url}/{sid}/answers",json={"sequence":0,"answer":"Example"},headers=self.headers).status_code,404)
        self.assertEqual(self.client.get(f"/interview/room/{sid}").status_code,404)
    def test_local_worker_api_lifecycle(self):
        sid=self.create()
        class Fixture:
            async def generate(self,request):
                import json
                return json.dumps({"question":"Explain example "+str(len(request["context"]["turns"]))+"."})
        async def process(jid):
            worker=QuestionWorker(self.app.state.session_factory,AIGateway(Fixture()),provider="fixture",model="offline")
            return await worker.run(jid)
        for seq in (0,2,4):
            with self.app.state.session_factory() as db:
                jid=db.scalar(select(AIQuestionJob.id).where(AIQuestionJob.session_id==sid,AIQuestionJob.sequence==seq))
            self.assertEqual(asyncio.run(process(jid)),"published")
            r=self.client.get(f"{self.url}/{sid}/turns").json()
            self.assertIsNone(r["question_state"])
            self.assertEqual(r["turns"][-1]["sequence"],seq)
            data={"sequence":seq,"answer":"Example response"}
            for _ in range(2):
                result=self.client.post(f"{self.url}/{sid}/answers",json=data,headers=self.headers)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()["question_state"],"queued" if seq<4 else None)
        self.assertEqual(result.json()["status"],"submitted")
        self.assertEqual(len(result.json()["turns"]),6)
        review=f"/api/v1/interviews/{sid}/evaluation"
        self.assertEqual(self.client.get(review).json(),{"status":"submitted","report":None,"source":"offline_fixture","evaluation_state":"queued"})
        with self.app.state.session_factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(AIEvaluationJob)),1)
        from app.modules.evaluation.worker import EvaluationWorker
        class FeedbackFixture:
            async def generate(self,request):
                import json
                return json.dumps({"rubric":"general-practice-v1","overall":72,"communication":70,"technical":None,
                    "strengths":["Example strength"],"improvements":["Example improvement"],"next_steps":["Practice"],
                    "answers":[{"sequence":i,"evidence":"Example response","feedback":"Example feedback"} for i in (1,3,5)]})
        async def evaluate():
            worker=EvaluationWorker(self.app.state.session_factory,AIGateway(FeedbackFixture()),provider="fixture",model="offline")
            return await worker.run(sid)
        self.assertEqual(asyncio.run(evaluate()),"completed")
        result=self.client.get(review).json()
        self.assertEqual(result["evaluation_state"],"completed")
        self.assertEqual(result["source"],"offline_fixture")
        self.assertEqual(result["report"]["overall"],72)
        page=self.client.get("/dashboard").text
        self.assertNotIn("Completed (offline test)",page) # Offline fixtures are not role interviews.
        self.assertNotIn("72/100",page)
        self.client.cookies.set("ic_session",self.b)
        self.assertEqual(self.client.get(review).status_code,404)
        self.client.cookies.set("ic_session",self.a)
        self.app.state.adaptive_fixture_enabled=False
        self.assertEqual(self.client.get(review).status_code,503)
        self.assertEqual(self.client.get(f"/interview/results/{sid}").status_code,503)
