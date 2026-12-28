from pydantic import ValidationError
import unittest
from sqlalchemy.orm import Session
from sqlalchemy import select
from pydantic import ValidationError
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import Base, User
from app.modules.auth.registration import RegistrationInput, register_candidate
from app.modules.auth.security import verify_password

class RegistrationTests(unittest.TestCase):
    def test_registration(self):
        engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                with self.assertRaises(ValidationError):
                    RegistrationInput(name=" Test User ",email="TEST@example.com",password="long password 123",role="admin")
                data=RegistrationInput(name=" Test User ",email="TEST@example.com",password="long password 123")
                self.assertTrue(register_candidate(db,data))
                self.assertFalse(register_candidate(db,data))
                user=db.scalar(select(User))
                self.assertEqual(user.role,"candidate")
                self.assertEqual(user.email,"test@example.com")
                self.assertIsNone(user.verified_at)
                self.assertTrue(verify_password(data.password,user.password_hash))
        finally:
            engine.dispose()
    def test_invalid_input(self):
        with self.assertRaises(ValidationError):
            RegistrationInput(name=" ",email="invalid",password="short")
        with self.assertRaises(ValidationError):
            RegistrationInput(name="Test",email="test@example.com",password="é"*40)
