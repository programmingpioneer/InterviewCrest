import unittest
from datetime import timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import Base, User, OTPChallenge, utcnow
from app.modules.auth.security import hash_password, verify_password
from app.modules.auth.service import issue_session, resolve_session
from app.modules.auth.recovery import issue_reset, reset_password

class RecoveryTests(unittest.TestCase):
    def test_reset(self):
        engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                user=User(email="reset@example.com",name="Test",password_hash=hash_password("old password 123"),verified_at=utcnow())
                db.add(user); db.flush()
                session=issue_session(db,user)
                old=issue_reset(db,user.id)
                token=issue_reset(db,user.id)
                from unittest.mock import patch
                with patch("app.modules.auth.recovery.hash_password",side_effect=AssertionError("Invalid token should not run bcrypt")):
                    self.assertFalse(reset_password(db,user.id,old,"new password 123"))
                self.assertFalse(reset_password(db,user.id,old,"new password 123"))
                self.assertFalse(reset_password(db,user.id+1,token,"new password 123"))
                self.assertTrue(reset_password(db,user.id,token,"new password 123"))
                self.assertFalse(reset_password(db,user.id,token,"another password 123"))
                self.assertIsNone(resolve_session(db,session))
                self.assertTrue(verify_password("new password 123",user.password_hash))
                expired=issue_reset(db,user.id)
                challenge=db.scalar(select(OTPChallenge).where(OTPChallenge.consumed_at.is_(None)))
                challenge.expires_at=utcnow()-timedelta(seconds=1)
                db.flush()
                self.assertFalse(reset_password(db,user.id,expired,"another password 123"))
        finally:
            engine.dispose()
