import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, func
from app.connected_web import create_connected_app
from app.db.models import Base, User, OTPChallenge, SupportRequest
from app.modules.auth.security import hash_password
from app.db.models import utcnow

class DeletionRequestTest(unittest.TestCase):
    def test_verified_pending_request(self):
        with TemporaryDirectory() as directory:
            path=Path(directory)/"test.sqlite"
            engine=create_engine("sqlite:///"+path.as_posix());Base.metadata.create_all(engine);engine.dispose()
            app=create_connected_app(path,"https://testserver")
            app.state.disposable_guest_preview=True
            pw="synthetic-passphrase-12"
            with app.state.session_factory.begin() as db:
                db.add_all([User(email="one@example.com",name="One",password_hash=hash_password(pw),role="candidate",verified_at=utcnow()),
                    User(email="two@example.com",name="Two",password_hash=hash_password(pw),role="candidate",verified_at=utcnow()),
                    User(email="third@example.org",name="Three",password_hash=hash_password(pw),role="candidate",verified_at=utcnow())])
            headers={"Origin":"https://testserver"}
            try:
                with TestClient(app,base_url="https://testserver") as c:
                    prefix="/api/v1/auth/deletion/"
                    self.assertEqual(c.get("/account/delete",follow_redirects=False).status_code,303)
                    self.assertEqual(c.post(prefix+"request-code",headers=headers,json={}).status_code,401)
                    def login(email):
                        result=c.post("/api/v1/auth/login",headers=headers,json={"email":email,"password":pw})
                        self.assertEqual(result.status_code,200)
                    login("third@example.org")
                    self.assertEqual(c.post(prefix+"request-code",headers=headers,json={}).status_code,503)
                    login("one@example.com")
                    page=c.get("/account/delete");self.assertEqual(page.status_code,200)
                    self.assertIn("one@example.com",page.text)
                    self.assertNotIn("amina.tariq",page.text)
                    self.assertIn("pending review",page.text.lower())
                    self.assertEqual(c.post(prefix+"request-code",headers={"Origin":"https://evil.example"},json={}).status_code,403)
                    issue=c.post(prefix+"request-code",headers=headers,json={});self.assertEqual(issue.status_code,202)
                    data=issue.json();self.assertEqual(data["delivery"],"simulated")
                    self.assertEqual(c.post(prefix+"request-code",headers=headers,json={}).status_code,429)
                    payload={"confirmation":"DELETE","challenge_id":data["challenge_id"],"code":data["preview_code"],"reason":"privacy"}
                    # Another account and wrong purpose cannot consume the request.
                    login("two@example.com")
                    self.assertEqual(c.post(prefix+"confirm",headers=headers,json=payload).status_code,400)
                    login("one@example.com")
                    bad=dict(payload,code="123456" if payload["code"]!="123456" else "654321")
                    self.assertEqual(c.post(prefix+"confirm",headers=headers,json=bad).status_code,400)
                    self.assertEqual(c.post(prefix+"confirm",headers=headers,json=dict(payload,confirmation="DELETE NOW")).status_code,422)
                    ok=c.post(prefix+"confirm",headers=headers,json=payload)
                    self.assertEqual(ok.status_code,202,ok.text);self.assertEqual(ok.json()["status"],"pending_review")
                    self.assertEqual(c.post(prefix+"confirm",headers=headers,json=payload).status_code,400)
                    self.assertEqual(c.get("/api/v1/auth/session-status").json(),{"authenticated":True})
                    with app.state.session_factory() as db:
                        self.assertEqual(db.scalar(select(func.count()).select_from(User)),3)
                        rows=db.scalars(select(SupportRequest)).all();self.assertEqual(len(rows),1)
                        self.assertEqual(rows[0].email,"one@example.com")
                        self.assertIn("no data deleted",rows[0].message)
                        row=db.scalar(select(OTPChallenge).where(OTPChallenge.purpose=="account_deletion"))
                        self.assertIsNotNone(row.consumed_at);self.assertEqual(row.attempts,2)
            finally: app.state.engine.dispose()
