from datetime import timedelta
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.db.models import User, AuthSession, utcnow
from app.modules.auth.security import new_session_token, token_digest

def issue_session(db: Session, user: User) -> str:
    if user.verified_at is None:
        raise ValueError("Verified account required")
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
    db.execute(update(AuthSession).where(AuthSession.token_digest==token_digest(token),
               AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
