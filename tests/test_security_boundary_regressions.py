"""Focused local security regressions; no live preview data or mail delivery."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, func
from app.connected_web import create_connected_app
from app.db.models import Base, Category, User, OTPChallenge, SupportRequest, utcnow
from app.modules.auth.security import hash_password
from app.modules.auth.service import issue_session

ORIGIN = "https://testserver"
WRITE = {"Origin": ORIGIN}
AUTH = "/api/v1/auth/"
DELETION = AUTH + "deletion/"
EMAIL = "security-owner@example.com"
OLD = "synthetic-old-passphrase"
NEW = "synthetic-new-passphrase"


class SecurityBoundaryRegression(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "isolated.sqlite"
        engine = create_engine("sqlite:///" + path.as_posix())
        Base.metadata.create_all(engine)
        engine.dispose()
        self.app = create_connected_app(path, ORIGIN)
        self.addCleanup(self.app.state.engine.dispose)
        self.app.state.guest_agents = None
        self.app.state.disposable_guest_preview = True
        with self.app.state.session_factory.begin() as db:
            user = User(email=EMAIL, name="Security Test", password_hash=hash_password(OLD), verified_at=utcnow())
            db.add_all([user, Category(id=1, slug="data-analyst",name="Data Analyst")])
            db.flush()
            self.token = issue_session(db,user)
        self.client = TestClient(self.app,base_url=ORIGIN)
        self.addCleanup(self.client.close)
        self.client.cookies.set("ic_session",self.token,domain="testserver.local",path="/")

    def issue_deletion(self):
        response=self.client.post(DELETION+"request-code",headers=WRITE,json={})
        self.assertEqual(response.status_code,202,response.text)
        data=response.json()
        return {"confirmation":"DELETE","challenge_id":data["challenge_id"],"code":data["preview_code"]}

    def assert_stale_deletion_rejected(self,payload):
        reply=self.client.post(DELETION+"confirm",headers=WRITE,json=payload)
        self.assertEqual(reply.status_code,400,reply.text)
        with self.app.state.session_factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(SupportRequest)),0)
            row=db.scalar(select(OTPChallenge).where(OTPChallenge.purpose=="account_deletion"))
            self.assertIsNotNone(row.consumed_at)

    def login_new(self):
        self.client.cookies.clear()
        response=self.client.post(AUTH+"login",headers=WRITE,json={"email":EMAIL,"password":NEW})
        self.assertEqual(response.status_code,200,response.text)

    def test_password_change_revokes_outstanding_deletion_challenge(self):
        payload=self.issue_deletion()
        result=self.client.post(AUTH+"change-password",headers=WRITE,json={"current_password":OLD,"new_password":NEW})
        self.assertEqual(result.status_code,200,result.text)
        self.login_new()
        self.assert_stale_deletion_rejected(payload)

    def test_password_reset_revokes_outstanding_deletion_challenge(self):
        payload=self.issue_deletion()
        response=self.client.post(AUTH+"forgot",headers=WRITE,json={"email":EMAIL})
        self.assertEqual(response.status_code,202)
        token=self.app.state.mailer.resets[-1][1]
        reset=self.client.post(AUTH+"reset",headers=WRITE,json={"email":EMAIL,"token":token,"password":NEW})
        self.assertEqual(reset.status_code,200,reset.text)
        self.login_new()
        self.assert_stale_deletion_rejected(payload)

    def test_invalid_guest_answer_never_echoes_private_submission(self):
        self.client.get("/guest/setup")
        start=self.client.post("/api/v1/guest-interviews",headers=WRITE,json={
            "attempt":str(uuid4()),"role":1,"level":"entry","focus":"balanced","live":False,"duration_seconds":60})
        self.assertEqual(start.status_code,201,start.text)
        sid=start.json()["url"].rsplit("/",1)[-1]
        private="SYNTHETIC-PRIVATE-TRANSCRIPT-987654"
        answer=self.client.post(f"/api/v1/guest-interviews/{sid}/answer",headers=WRITE,json={
            "index":0,"text":private+"x"*4000,"capture":"voice"})
        self.assertEqual(answer.status_code,422)
        self.assertNotIn(private,answer.text)
        self.assertEqual(answer.headers["cache-control"],"no-store")

    def test_invalid_legacy_answer_never_echoes_private_submission(self):
        private="SYNTHETIC-PRIVATE-TRANSCRIPT-987654"
        answer=self.client.post("/api/v1/interviews/123/answers",headers=WRITE,json={
            "sequence":0,"answer":private+"x"*4000})
        self.assertEqual(answer.status_code,422)
        self.assertNotIn(private,answer.text)
        self.assertEqual(answer.headers["cache-control"],"no-store")

    def test_deletion_otp_attempt_cap_and_sensitive_rate_limit(self):
        payload=self.issue_deletion()
        bad=dict(payload,code="123456" if payload["code"]!="123456" else "654321")
        for _ in range(5):
            self.assertEqual(self.client.post(DELETION+"confirm",headers=WRITE,json=bad).status_code,400)
        self.assertEqual(self.client.post(DELETION+"confirm",headers=WRITE,json=payload).status_code,400)
        for _ in range(4):
            self.assertEqual(self.client.post(DELETION+"confirm",headers=WRITE,json=payload).status_code,400)
        limited=self.client.post(DELETION+"confirm",headers=WRITE,json=payload)
        self.assertEqual(limited.status_code,429)
        self.assertEqual(limited.headers["retry-after"],"600")
        with self.app.state.session_factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(SupportRequest)),0)
            row=db.scalar(select(OTPChallenge).where(OTPChallenge.purpose=="account_deletion"))
            self.assertEqual(row.attempts,5)
