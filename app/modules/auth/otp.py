"""OTP primitives. Caller owns transaction and delivery."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.db.models import OTPChallenge, utcnow

MAX_ATTEMPTS = 5

def digest_code(secret: bytes, challenge_id: int, code: str) -> str:
    if len(secret)<32:
        raise ValueError("OTP secret must contain at least 32 bytes")
    return hmac.new(secret, f"otp:verify:{challenge_id}:{code}".encode(), hashlib.sha256).hexdigest()

def challenge_handle(secret: bytes, user_id: int, challenge_id: int) -> str:
    """Public opaque verification handle. Distinct domain from the code digest."""
    if len(secret)<32:
        raise ValueError("OTP secret too short")
    return hmac.new(secret, f"otp:handle:{user_id}:{challenge_id}".encode(), hashlib.sha256).hexdigest()


def verify_handle(db: Session, user_id: int, handle: str, code: str, secret: bytes) -> bool:
    # Resolve only this user's active challenge; do not let a guessed row ID
    # exhaust another person's OTP attempts.
    cid=db.scalar(select(OTPChallenge.id).where(
        OTPChallenge.user_id==user_id, OTPChallenge.purpose=="verify",
        OTPChallenge.consumed_at.is_(None), OTPChallenge.expires_at>utcnow(),
        OTPChallenge.attempts<MAX_ATTEMPTS).order_by(OTPChallenge.id.desc()).limit(1))
    if cid is None or not hmac.compare_digest(challenge_handle(secret,user_id,cid),handle):
        return False
    return verify_code(db,user_id,cid,code,secret)


def issue_code(db: Session, user_id: int, secret: bytes):
    if len(secret)<32:
        raise ValueError("OTP secret too short")
    now=utcnow()
    db.execute(update(OTPChallenge).where(OTPChallenge.user_id==user_id,
        OTPChallenge.purpose=="verify", OTPChallenge.consumed_at.is_(None))
        .values(consumed_at=now))
    code=f"{secrets.randbelow(1000000):06d}"
    challenge=OTPChallenge(user_id=user_id,purpose="verify",digest="pending",
        expires_at=now+timedelta(minutes=10))
    db.add(challenge)
    db.flush()
    challenge.digest=digest_code(secret,challenge.id,code)
    db.flush()
    return challenge.id,code

def verify_code(db: Session, user_id: int, challenge_id: int, code: str, secret: bytes) -> bool:
    if len(code)!=6 or not code.isascii() or not code.isdigit():
        return False
    now=utcnow()
    eligible=(OTPChallenge.id==challenge_id, OTPChallenge.user_id==user_id,
        OTPChallenge.purpose=="verify", OTPChallenge.consumed_at.is_(None),
        OTPChallenge.expires_at>now, OTPChallenge.attempts<MAX_ATTEMPTS)
    expected=digest_code(secret,challenge_id,code)
    result=db.execute(update(OTPChallenge).where(*eligible,OTPChallenge.digest==expected)
        .values(consumed_at=now,attempts=OTPChallenge.attempts+1))
    if result.rowcount==1:
        return True
    db.execute(update(OTPChallenge).where(*eligible).values(attempts=OTPChallenge.attempts+1))
    return False
