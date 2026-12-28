"""Password recovery service. Caller must commit atomically and rate-limit issuance."""
import secrets
from datetime import timedelta
from sqlalchemy import update
from sqlalchemy.orm import Session
from app.db.models import OTPChallenge, User, AuthSession, utcnow
from app.modules.auth.security import hash_password, token_digest

def issue_reset(db: Session, user_id: int) -> str:
    now=utcnow()
    db.execute(update(OTPChallenge).where(OTPChallenge.user_id==user_id,
        OTPChallenge.purpose=="password_reset",OTPChallenge.consumed_at.is_(None))
        .values(consumed_at=now))
    token=secrets.token_urlsafe(32)
    db.add(OTPChallenge(user_id=user_id,purpose="password_reset",
        digest=token_digest(token),expires_at=now+timedelta(minutes=15)))
    db.flush()
    return token

def reset_password(db: Session, user_id: int, token: str, password: str) -> bool:
    if not token or len(token)>128:
        return False
    # Validate cheaply before attempting to consume the token; do not
    # perform expensive bcrypt work for invalid or expired reset tokens.
    if len(password)<12 or len(password.encode("utf-8"))>72:
        raise ValueError("Invalid password length")
    now=utcnow()
    result=db.execute(update(OTPChallenge).where(OTPChallenge.user_id==user_id,
        OTPChallenge.purpose=="password_reset",OTPChallenge.digest==token_digest(token),
        OTPChallenge.consumed_at.is_(None),OTPChallenge.expires_at>now)
        .values(consumed_at=now))
    if result.rowcount!=1:
        return False
    digest=hash_password(password)
    db.execute(update(User).where(User.id==user_id).values(password_hash=digest))
    db.execute(update(AuthSession).where(AuthSession.user_id==user_id,
        AuthSession.revoked_at.is_(None)).values(revoked_at=now))
    # Credential rotation also invalidates pending sensitive account actions.
    db.execute(update(OTPChallenge).where(OTPChallenge.user_id==user_id,
        OTPChallenge.purpose.in_(("password_reset","account_deletion")),OTPChallenge.consumed_at.is_(None))
        .values(consumed_at=now))
    return True
