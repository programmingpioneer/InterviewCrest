import unittest
import secrets
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app
from app.core.config import Settings
from app.db.session import build_engine, build_session_factory
from app.db.models import Base
from app.modules.auth.router import router
from app.integrations.mail import TestMailer

class AuthAPITests(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+Path(d,"test.db").as_posix()))
            try:
                Base.metadata.create_all(engine)
                app=create_app()
                app.include_router(router,prefix="/api/v1")
                app.state.session_factory=build_session_factory(engine)
                app.state.otp_secret=secrets.token_bytes(32)
                app.state.mailer=TestMailer()
                with TestClient(app,base_url="https://testserver") as c:
                    p="/api/v1/auth/"
                    credentials={"email":"test@example.com","password":"long password 123"}
                    r=c.post(p+"register",json={**credentials,"name":"Test"})
                    self.assertEqual(r.status_code,202)
                    cid=r.json()["challenge_id"]
                    self.assertEqual(c.post(p+"login",json=credentials).status_code,401)
                    code=app.state.mailer.messages[0][1]
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":cid,"code":code}).status_code,200)
                    r=c.post(p+"login",json=credentials)
                    self.assertEqual(r.status_code,200)
                    self.assertIn("HttpOnly",r.headers["set-cookie"])
                    self.assertIn("Secure",r.headers["set-cookie"])
                    self.assertEqual(c.get(p+"me").json()["role"],"candidate")
                    self.assertEqual(c.post(p+"logout").status_code,200)
                    self.assertEqual(c.get(p+"me").status_code,401)
            finally:
                engine.dispose()
