import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from app.db.models import Base, User, Category, InterviewSession, InterviewTurn, Evaluation, utcnow
from app.db.session import build_engine
from app.core.config import Settings
from app.connected_web import create_connected_app
from app.modules.auth.service import issue_session
from app.modules.evaluation.service import save_report

class EvaluationTest(unittest.TestCase):
    def test_private_validated_atomic_report(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
            Base.metadata.create_all(engine)
            engine.dispose()
            app=create_connected_app(path,"https://testserver")
            try:
                with app.state.session_factory() as db:
                    a=User(email="a@example.com",name="A",password_hash="unused",verified_at=utcnow())
                    b=User(email="b@example.com",name="B",password_hash="unused",verified_at=utcnow())
                    category=Category(name="General",slug="general")
                    db.add_all([a,b,category]); db.flush()
                    session=InterviewSession(user_id=a.id,category_id=category.id,status="submitted",level="student",language="en")
                    db.add(session); db.flush()
                    db.add_all([InterviewTurn(session_id=session.id,sequence=i,speaker="ai" if i%2==0 else "candidate",content=f"Example {i}") for i in range(6)])
                    aid,bid,sid=a.id,b.id,session.id
                    at=issue_session(db,a); bt=issue_session(db,b)
                    db.commit()
                # Synthetic fixture for validation only; never exposed through a deployed evaluator.
                fixture={"rubric":"general-practice-v1","overall":65,"communication":60,"technical":None,
                    "strengths":["Example strength"],"improvements":["Example improvement"],"next_steps":["Practice"],
                    "answers":[{"sequence":i,"evidence":f"Example {i}","feedback":"Example feedback"} for i in (1,3,5)]}
                with TestClient(app,base_url="https://testserver") as client:
                    url=f"/api/v1/interviews/{sid}/evaluation"
                    self.assertEqual(client.get(url).status_code,401)
                    page_url=f"/interview/results/{sid}"
                    self.assertEqual(client.get(page_url,follow_redirects=False).status_code,303)
                    client.cookies.set("ic_session",bt)
                    self.assertEqual(client.get(url).status_code,404)
                    self.assertEqual(client.get(page_url).status_code,404)
                    client.cookies.set("ic_session",at)
                    self.assertEqual(client.get(url).json(),{"status":"submitted","report":None})
                    page=client.get(page_url)
                    self.assertEqual(page.status_code,200)
                    self.assertEqual(page.headers["cache-control"],"no-store")
                    self.assertIn(f'data-session="{sid}"',page.text)
                    self.assertEqual(client.get("/v2-static/results.js").status_code,200)
                    self.assertNotIn(page_url,client.get("/dashboard").text) # Legacy non-role report remains directly owner-accessible.
                    with app.state.session_factory() as db:
                        for invalid in (dict(fixture,overall=101),dict(fixture,technical=90),dict(fixture,overall="65"),dict(fixture,answers=fixture["answers"][:2])):
                            with self.assertRaises(ValueError): save_report(db,sid,aid,invalid)
                        forged=dict(fixture,answers=[dict(x,evidence="not in transcript") for x in fixture["answers"]])
                        with self.assertRaises(ValueError): save_report(db,sid,aid,forged)
                        with self.assertRaises(LookupError): save_report(db,sid,bid,fixture)
                        save_report(db,sid,aid,fixture); db.rollback()
                    self.assertEqual(client.get(url).json()["status"],"submitted")
                    with app.state.session_factory() as db:
                        save_report(db,sid,aid,fixture); db.commit()
                        with self.assertRaises(ValueError): save_report(db,sid,aid,fixture)
                        self.assertEqual(db.scalar(select(func.count()).select_from(Evaluation)),1)
                    result=client.get(url).json()
                    self.assertEqual(result["status"],"completed")
                    self.assertEqual(result["report"],fixture)
                    self.assertTrue(result["recommended_guides"])
                    self.assertEqual(result["recommended_guides"][0]["id"],"star-method")
                    client.cookies.set("ic_session",bt)
                    self.assertEqual(client.get(url).status_code,404)
                    self.assertEqual(client.get(page_url).status_code,404)
            finally:
                app.state.engine.dispose()
