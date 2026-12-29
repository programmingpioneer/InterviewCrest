"""Verification resend is bound to the current pending registration."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import secrets
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select, func
from app.core.config import Settings
from app.db.session import build_engine, build_session_factory
from app.db.models import Base, User, OTPChallenge, MailOutboxJob, utcnow
from app.modules.auth.mail_worker import drain_one
from app.staging_auth import build_staging_auth


class _Mailer:
    def __init__(self):
        self.sent = []
        self.fail = False

    def send(self, purpose, recipient, value, job_id):
        if self.fail:
            raise RuntimeError("Synthetic mail delivery failure")
        self.sent.append((purpose, recipient, value))
        return "fixture-" + job_id


class VerificationResendTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        engine = build_engine(Settings("test", "https://stage.example.com", "",
            "sqlite:///" + Path(temp.name, "db.sqlite").as_posix()))
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.factory = build_session_factory(engine)
        self.secret = secrets.token_bytes(32)
        self.mailer = _Mailer()
        self.app = build_staging_auth(self.factory, self.secret, "https://stage.example.com",
            self.mailer, ["candidate@example.com", "second@example.com"])
        self.client = self.enterContext(TestClient(self.app, base_url="https://stage.example.com",
            headers={"Origin": "https://stage.example.com"}))
        self.email = "candidate@example.com"

    def post(self, endpoint, **data):
        return self.client.post("/api/v1/auth/" + endpoint, json=data)

    def signup(self, email=None):
        result = self.post("register", email=email or self.email, name="Fixture Candidate",
                           password="fixture " + secrets.token_urlsafe(18))
        self.assertEqual(result.status_code, 202)
        return result.json()["challenge_id"]

    def resend(self, handle, email=None):
        return self.post("resend-verification", email=email or self.email, challenge_id=handle)

    def delivery(self, handle):
        return self.post("verification-delivery", email=self.email, challenge_id=handle)

    def tick(self):
        return drain_one(self.factory, self.secret, self.mailer)

    def test_resend_rotates_only_current_handle_and_reports_actual_delivery(self):
        original = self.signup()
        self.assertTrue(self.tick())
        old_code = self.mailer.sent[-1][2]
        with self.factory() as db:
            password_hash = db.scalar(select(User.password_hash))
        result = self.resend(original)
        self.assertEqual(result.status_code, 202)
        fresh = result.json()["challenge_id"]
        self.assertNotEqual(original, fresh)
        self.assertEqual(result.json()["delivery"], "queued")
        self.assertNotIn("preview_code", result.json())
        self.assertEqual(self.delivery(fresh).json(), {"delivery": "queued"})
        self.assertTrue(self.tick())
        self.assertEqual(self.delivery(fresh).json(), {"delivery": "sent"})
        new_code = self.mailer.sent[-1][2]
        self.assertEqual(self.post("verify", email=self.email, challenge_id=original, code=old_code).status_code, 400)
        self.assertEqual(self.post("verify", email=self.email, challenge_id=fresh, code=new_code).status_code, 200)
        self.assertEqual(self.resend(fresh).status_code, 400)
        with self.factory() as db:
            self.assertEqual(db.scalar(select(User.password_hash)), password_hash)

    def test_stale_other_account_and_random_handles_cannot_resend(self):
        first = self.signup()
        second = self.signup("second@example.com")
        with self.factory() as db:
            count = db.scalar(select(func.count()).select_from(MailOutboxJob))
        self.assertEqual(self.resend(first, "second@example.com").status_code, 400)
        self.assertEqual(self.resend(secrets.token_hex(32), "outside@example.com").status_code, 400)
        self.assertEqual(self.resend(second, self.email).status_code, 400)
        with self.factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(MailOutboxJob)), count)
        fresh = self.resend(first)
        self.assertEqual(fresh.status_code, 202)
        self.assertEqual(self.delivery(first).status_code, 400)

    def test_expired_current_handle_can_retry_and_budget_preserves_new_challenge(self):
        handle = self.signup()
        with self.factory.begin() as db:
            db.scalar(select(OTPChallenge)).expires_at = utcnow() - timedelta(seconds=5)
        for _ in range(3):
            result = self.resend(handle)
            self.assertEqual(result.status_code, 202)
            handle = result.json()["challenge_id"]
        limited = self.resend(handle)
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)
        self.assertEqual(self.delivery(handle).json(), {"delivery": "queued"})
        self.assertTrue(self.tick())
        self.assertEqual(self.delivery(handle).json(), {"delivery": "sent"})
        self.assertEqual(self.post("verify", email=self.email, challenge_id=handle,
                         code=self.mailer.sent[-1][2]).status_code, 200)

    def test_failed_worker_is_not_reported_sent(self):
        handle = self.signup()
        new = self.resend(handle)
        self.assertEqual(new.status_code, 202)
        fresh = new.json()["challenge_id"]
        self.mailer.fail = True
        self.assertTrue(self.tick())
        self.assertEqual(self.delivery(fresh).json(), {"delivery": "failed"})
        self.assertEqual(self.mailer.sent, [])

    def test_cross_origin_denied(self):
        handle = self.signup()
        denied = self.client.post("/api/v1/auth/resend-verification",
            json={"email": self.email, "challenge_id": handle},
            headers={"Origin": "https://wrong.example.com"})
        self.assertEqual(denied.status_code, 403)


    def test_disposable_mail_is_simulated_and_only_example_accounts_receive_preview_codes(self):
        from app.main import create_app
        from app.modules.auth.router import router
        from app.integrations.mail import TestMailer
        app = create_app()
        app.include_router(router, prefix="/api/v1")
        app.state.session_factory = self.factory
        app.state.otp_secret = self.secret
        app.state.mailer = TestMailer()
        app.state.disposable_guest_preview = True
        with TestClient(app, base_url="https://testserver") as client:
            for address in ("local@example.com", "local@example.org"):
                registered = client.post("/api/v1/auth/register", json={"email": address,
                    "name": "Fixture local", "password": "fixture " + secrets.token_urlsafe(18)})
                self.assertEqual(registered.status_code, 202)
                resent = client.post("/api/v1/auth/resend-verification", json={"email": address,
                    "challenge_id": registered.json()["challenge_id"]})
                self.assertEqual(resent.status_code, 202)
                self.assertEqual(resent.json()["delivery"], "simulated")
                self.assertEqual("preview_code" in resent.json(), address.endswith("@example.com"))
                latest = app.state.mailer.messages[-1][1]
                verified = client.post("/api/v1/auth/verify", json={"email": address,
                    "challenge_id": resent.json()["challenge_id"], "code": latest})
                self.assertEqual(verified.status_code, 200)
