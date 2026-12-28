import unittest
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import Base, User, utcnow
from app.modules.auth.security import hash_password, verify_password, token_digest
from app.modules.auth.service import issue_session, resolve_session, revoke_session

class AuthTests(unittest.TestCase):
    def test_password(self):
        digest=hash_password("correct horse battery staple")
        self.assertTrue(verify_password("correct horse battery staple",digest))
        self.assertFalse(verify_password("wrong password",digest))
        self.assertFalse(verify_password("x"*73,digest))
        with self.assertRaises(ValueError):
            hash_password("short")
    def test_session_lifecycle(self):
        engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                user=User(email="test@example.invalid",name="Test",password_hash="dummy")
                db.add(user); db.flush()
                with self.assertRaises(ValueError):
                    issue_session(db,user)
                user.verified_at=utcnow()
                token=issue_session(db,user)
                self.assertNotEqual(token,token_digest(token))
                self.assertEqual(resolve_session(db,token).id,user.id)
                self.assertIsNone(resolve_session(db,"invalid"))
                stale_hash=user.password_hash
                user.password_hash="changed digest"
                db.flush()
                with self.assertRaises(ValueError):
                    issue_session(db,user,expected_password_hash=stale_hash)
                revoke_session(db,token)
                self.assertIsNone(resolve_session(db,token))
        finally:
            engine.dispose()
