import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.connected_web import create_connected_app
from app.core.config import Settings
from app.db.models import Base, User, Category, Evaluation, utcnow
from app.db.session import build_engine
from app.modules.auth.service import issue_session
from app.modules.learning.practice import PRACTICE

class BackendReferenceReportTest(unittest.TestCase):
    def test_all_published_topic_rubrics(self):
        from app.modules.evaluation.reference import detect,rubrics
        count=0
        for slug, item in rubrics().items():
            for rule in item["topic"]:
                with self.subTest(slug=slug,question=rule["question"]):
                    self.assertEqual(detect(rule["outline"],rule["question"],rule)["score"],100)
                    self.assertEqual(detect("I have no idea",rule["question"],rule)["score"],0)
                    self.assertEqual(detect(rule["question"],rule["question"],rule)["score"],0)
                count+=1
        self.assertEqual(count,72)

    def test_saved_topic_report_is_server_generated_and_private(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"report.sqlite"
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
            Base.metadata.create_all(engine); engine.dispose()
            app=create_connected_app(path,"https://testserver")
            try:
                with app.state.session_factory.begin() as db:
                    owner=User(email="owner@example.com",name="Owner",password_hash="unused",verified_at=utcnow())
                    other=User(email="other@example.com",name="Other",password_hash="unused",verified_at=utcnow())
                    db.add_all([owner,other,Category(id=1,name="Software Engineer",slug="software-engineering")]);db.flush()
                    own=issue_session(db,owner); outsider=issue_session(db,other)
                with TestClient(app,base_url="https://testserver") as c:
                    c.cookies.set("ic_session",own)
                    headers={"Origin":"https://testserver"}
                    for answer_mode in ("reference","unrelated","role"):
                        payload={"category_id":1,"level":"entry","language":"en"}
                        if answer_mode=="role":payload["practice"]="role"
                        else:payload["topic"]="software-engineering/encapsulation"
                        sid=c.post("/api/v1/interviews",json=payload,headers={**headers,"Idempotency-Key":str(uuid4())}).json()["id"]
                        url=f"/api/v1/interviews/{sid}/evaluation"
                        self.assertIsNone(c.get(url).json()["report"])
                        self.assertEqual(c.post(f"/api/v1/interviews/{sid}/start",headers=headers).status_code,200)
                        answers=[a for q,a in PRACTICE["software-engineering/encapsulation"]] if answer_mode=="reference" else ["A ransomware demand for payment.", "I have no idea.", "Thank you, next."]
                        for seq,answer in zip((0,2,4),answers):
                            response=c.post(f"/api/v1/interviews/{sid}/answers",json={"sequence":seq,"answer":answer},headers=headers)
                            self.assertEqual(response.status_code,200,response.text)
                        result=c.get(url).json()
                        self.assertEqual(result["source"],"server_reference_coverage")
                        report=result["report"]
                        self.assertEqual(report["score"],100 if answer_mode=="reference" else 0)
                        self.assertEqual(report["total"],9)
                        self.assertEqual(len(report["items"]),3)
                        self.assertEqual(report["items"][0]["guide"],"/v2-static/public-guides/software-engineering/encapsulation.html")
                        self.assertGreater(report["transcript_words"],0)
                        self.assertIsNone(report["speaking_pace"])
                        self.assertTrue(report["items"][0]["feedback"])
                        with app.state.session_factory() as db:
                            row=db.scalar(select(Evaluation).where(Evaluation.session_id==sid,Evaluation.version==2))
                            self.assertIsNotNone(row)
                            self.assertEqual(json.loads(row.feedback),report)
                        page=c.get(f"/interview/results/{sid}")
                        self.assertIn("data-backend-report=",page.text)
                        self.assertIn("Server reference check",page.text)
                        self.assertEqual(c.get(url).json(),result)
                        c.cookies.set("ic_session",outsider)
                        self.assertEqual(c.get(url).status_code,404)
                        c.cookies.set("ic_session",own)
            finally:
                app.state.engine.dispose()
