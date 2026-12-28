import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from app.connected_web import create_connected_app
from app.core.config import Settings
from app.db.models import Base, User, Category, utcnow
from app.db.session import build_engine
from app.modules.auth.service import issue_session

class DedicatedWorkspacesTest(unittest.TestCase):
    def test_workspace_urls_own_mode_and_history(self):
        origin="https://testserver"
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"workspace.sqlite"
            engine=build_engine(Settings("test",origin,"","sqlite:///"+path.as_posix()))
            Base.metadata.create_all(engine);engine.dispose()
            app=create_connected_app(path,origin)
            try:
                with app.state.session_factory.begin() as db:
                    a=User(email="a@example.com",name="A",password_hash="unused",verified_at=utcnow())
                    b=User(email="b@example.com",name="B",password_hash="unused",verified_at=utcnow())
                    db.add_all([a,b,Category(id=1,name="Software Engineer",slug="software-engineering")]);db.flush()
                    own=issue_session(db,a);other=issue_session(db,b)
                with TestClient(app,base_url=origin) as c:
                    self.assertIn('href="/guest/setup"',c.get("/").text)
                    self.assertEqual(c.get("/topic-interview",follow_redirects=False).headers["location"],"/articles")
                    self.assertEqual(c.get("/role-interview",follow_redirects=False).headers["location"],"/guest/setup")
                    c.cookies.set("ic_session",own)
                    ids={}
                    for mode in ("topic","role"):
                        url=f"/{mode}-interview"
                        params={"category_id":1,"level":"entry","language":"en"}
                        if mode=="topic":params["topic"]="software-engineering/encapsulation"
                        else:params["practice"]="role"
                        h={"Origin":origin}
                        sid=c.post("/api/v1/interviews",headers={**h,"Idempotency-Key":str(uuid4())},json=params).json()["id"]
                        ids[mode]=sid
                        self.assertEqual(c.get(f"{url}/room/{sid}").status_code,200)
                        self.assertEqual(c.post(f"/api/v1/interviews/{sid}/start",headers=h).status_code,200)
                        for seq in (0,2,4):
                            self.assertEqual(c.post(f"/api/v1/interviews/{sid}/answers",headers=h,json={"sequence":seq,"answer":"I have no idea"}).status_code,200)
                    for mode in ("topic","role"):
                        other_mode="topic" if mode=="role" else "role"
                        sid=ids[mode]
                        prefix=f"/{mode}-interview"
                        history=c.get(prefix+"/history")
                        self.assertIn(f'{prefix}/reports/{sid}',history.text)
                        self.assertNotIn(f'/interview/results/{ids[other_mode]}',history.text)
                        self.assertNotIn(f'/reports/{ids[other_mode]}',history.text)
                        self.assertEqual(c.get(prefix+"/progress").status_code,200)
                        self.assertEqual(c.get(f"{prefix}/reports/{sid}").status_code,200)
                        self.assertEqual(c.get(f"/{other_mode}-interview/reports/{sid}").status_code,404)
                        self.assertEqual(c.get(f"/{other_mode}-interview/room/{sid}").status_code,404)
                    self.assertEqual(c.get("/topic-interview?topic=data-science-ai/joins",follow_redirects=False).headers["location"],"/articles")
                    self.assertEqual(c.get("/role-interview?topic=data-science-ai/joins",follow_redirects=False).headers["location"],"/articles")
                    c.cookies.set("ic_session",other)
                    for mode,sid in ids.items():
                        self.assertEqual(c.get(f"/{mode}-interview/reports/{sid}").status_code,404)
            finally:app.state.engine.dispose()
