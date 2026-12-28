import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base, User, utcnow
from app.modules.auth.service import issue_session

class ArticleHelpfulTests(unittest.TestCase):
    def test_shared_persisted_count_and_auth(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.sqlite"
            engine=create_engine("sqlite:///"+path.as_posix())
            Base.metadata.create_all(engine);engine.dispose()
            app=create_connected_app(path,"https://testserver")
            try:
                with app.state.session_factory.begin() as db:
                    people=[User(name="QA",email=f"helpful{i}@example.com",password_hash="unused",verified_at=utcnow()) for i in range(2)]
                    db.add_all(people);db.flush()
                    tokens=[issue_session(db,user) for user in people]
                with TestClient(app,base_url="https://testserver") as c:
                    route="/api/v1/articles/star/helpful";h={"Origin":"https://testserver"}
                    self.assertEqual(c.get(route).json(),{"count":0,"helpful":False,"authenticated":False})
                    self.assertEqual(c.post(route,json={"helpful":True},headers=h).status_code,401)
                    c.cookies.set("ic_session",tokens[0])
                    self.assertEqual(c.post(route,json={"helpful":True},headers=h).json()["count"],1)
                    self.assertEqual(c.post(route,json={"helpful":True},headers=h).json()["count"],1)
                    c.cookies.set("ic_session",tokens[1])
                    self.assertEqual(c.get(route).json(),{"count":1,"helpful":False,"authenticated":True})
                    self.assertEqual(c.post(route,json={"helpful":True},headers=h).json()["count"],2)
                    self.assertEqual(c.post(route,json={"helpful":False},headers={"Origin":"https://evil.example"}).status_code,403)
                    self.assertEqual(c.post(route,json={"helpful":"true"},headers=h).status_code,422)
                    self.assertEqual(c.post(route,json={"helpful":False},headers=h).json()["count"],1)
                    self.assertEqual(c.get("/api/v1/articles/not-a-guide/helpful").status_code,404)
                    c.cookies.clear()
                    self.assertEqual(c.get(route).json()["count"],1)
            finally:
                app.state.engine.dispose()
