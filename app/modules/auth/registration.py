from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from app.db.models import User
from app.modules.auth.security import hash_password

class RegistrationInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=72)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()
        if len(value)<2 or any(ord(c)<32 for c in value):
            raise ValueError("Invalid name")
        return value

    @field_validator("password")
    @classmethod
    def validate_bytes(cls, value):
        if len(value.encode("utf-8"))>72:
            raise ValueError("Password exceeds bcrypt byte limit")
        return value

def register_candidate(db: Session, data: RegistrationInput) -> bool:
    email = str(data.email).strip().casefold()
    digest = hash_password(data.password)
    try:
        with db.begin_nested():
            db.add(User(name=data.name,email=email,password_hash=digest,role="candidate"))
            db.flush()
    except IntegrityError:
        if db.scalar(select(User.id).where(User.email==email)) is not None:
            return False
        raise
    return True
