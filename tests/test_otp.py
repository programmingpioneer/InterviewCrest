import unittest
import secrets
from datetime import timedelta
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import Base, User, OTPChallenge, utcnow
from app.modules.auth.otp import issue_code, verify_code, challenge_handle, verify_handle

class OTPTests(unittest.TestCase):
    def setUp(self):
        self.engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        Base.metadata.create_all(self.engine)
        self.db=Session(self.engine)
        user=User(email="otp@example.com",name="Test",password_hash="dummy")
        self.db.add(user); self.db.flush()
        self.uid=user.id
        self.secret=secrets.token_bytes(32)
    def tearDown(self):
        self.db.close(); self.engine.dispose()
    def test_single_use(self):
        cid,code=issue_code(self.db,self.uid,self.secret)
        self.assertNotEqual(self.db.get(OTPChallenge,cid).digest,code)
        self.assertFalse(verify_code(self.db,self.uid+1,cid,code,self.secret))
        self.assertTrue(verify_code(self.db,self.uid,cid,code,self.secret))
        self.assertFalse(verify_code(self.db,self.uid,cid,code,self.secret))
    def test_attempt_limit(self):
        cid,code=issue_code(self.db,self.uid,self.secret)
        wrong="000000" if code!="000000" else "111111"
        for _ in range(5):
            self.assertFalse(verify_code(self.db,self.uid,cid,wrong,self.secret))
        self.assertFalse(verify_code(self.db,self.uid,cid,code,self.secret))
    def test_expiry_and_resend(self):
        cid,code=issue_code(self.db,self.uid,self.secret)
        self.db.get(OTPChallenge,cid).expires_at=utcnow()-timedelta(seconds=1)
        self.db.flush()
        self.assertFalse(verify_code(self.db,self.uid,cid,code,self.secret))
        cid,code=issue_code(self.db,self.uid,self.secret)
        new_id,new_code=issue_code(self.db,self.uid,self.secret)
        self.assertFalse(verify_code(self.db,self.uid,cid,code,self.secret))
        self.assertTrue(verify_code(self.db,self.uid,new_id,new_code,self.secret))

    def test_handle_is_bound_to_current_challenge_and_user(self):
        cid,code=issue_code(self.db,self.uid,self.secret)
        handle=challenge_handle(self.secret,self.uid,cid)
        self.assertFalse(verify_handle(self.db,self.uid,"f"*64 if handle!="f"*64 else "e"*64,code,self.secret))
        self.assertEqual(self.db.get(OTPChallenge,cid).attempts,0)
        other=User(email="other@example.com",name="Other",password_hash="dummy")
        self.db.add(other)
        self.db.flush()
        other_id,other_code=issue_code(self.db,other.id,self.secret)
        self.assertFalse(verify_handle(self.db,other.id,handle,other_code,self.secret))
        self.assertEqual(self.db.get(OTPChallenge,other_id).attempts,0)
        fresh,new_code=issue_code(self.db,self.uid,self.secret)
        self.assertFalse(verify_handle(self.db,self.uid,handle,code,self.secret))
        self.assertTrue(verify_handle(self.db,self.uid,challenge_handle(self.secret,self.uid,fresh),new_code,self.secret))
