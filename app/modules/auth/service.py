from datetime import timedelta
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.db.models import User, AuthSession, utcnow
from app.modules.auth.security import new_session_token, token_digest

def issue_session(db: Session, user: User, *, expected_password_hash: str | None = None) -> str:
    if user.verified_at is None:
        raise ValueError("Verified account required")
    if expected_password_hash is not None:
        # Acquire the user's write lock and recheck the digest used for login.
        # A concurrent reset either revokes the session afterward, or wins
        # first and causes this guarded login to fail.
        guarded=db.execute(update(User).where(User.id==user.id,
            User.password_hash==expected_password_hash, User.verified_at.is_not(None))
            .values(password_hash=User.password_hash).execution_options(synchronize_session=False))
        if guarded.rowcount!=1:
            raise ValueError("Credentials changed")
    token = new_session_token()
    db.add(AuthSession(user_id=user.id, token_digest=token_digest(token),
                       expires_at=utcnow()+timedelta(hours=12)))
    db.flush()
    return token

def resolve_session(db: Session, token: str) -> User | None:
    if not token or len(token)>128:
        return None
    return db.scalar(select(User).join(AuthSession, AuthSession.user_id==User.id)
        .where(AuthSession.token_digest==token_digest(token),
               AuthSession.revoked_at.is_(None), AuthSession.expires_at>utcnow(),
               User.verified_at.is_not(None)))

def revoke_session(db: Session, token: str) -> None:
    if not token or len(token)>128:
        return
    db.execute(update(AuthSession).where(AuthSession.token_digest==token_digest(token),
               AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
