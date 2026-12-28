"""Initialize a private workspace identity exactly once after verified signup."""
import re
import secrets
import unicodedata
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db.models import CandidateWorkspaceProfile


def initialize_handle(db,user):
    """Caller owns the user creation/verification transaction; never edit existing profiles."""
    lookup=select(CandidateWorkspaceProfile).where(CandidateWorkspaceProfile.user_id==user.id).with_for_update()
    profile=db.scalar(lookup)
    if profile is not None:
        return profile.handle,False
    base=unicodedata.normalize("NFKD",user.name).encode("ascii","ignore").decode().lower()
    base=re.sub(r"[^a-z0-9]+","-",base).strip("-")[:32].rstrip("-") or "candidate"
    if len(base)<3:
        base+="-user"
    def with_suffix(suffix):
        return base[:32-len(suffix)-1].rstrip("-")+"-"+suffix
    candidates=[base,with_suffix(secrets.token_hex(2))]
    candidates.extend(with_suffix(secrets.token_hex(4)) for _ in range(4))
    for handle in candidates:
        try:
            with db.begin_nested():
                db.add(CandidateWorkspaceProfile(user_id=user.id,handle=handle))
                db.flush()
            return handle,True
        except IntegrityError:
            # Savepoint only: keep verified account and OTP atomic. A collision
            # cannot reserve the other person's handle or overwrite their profile.
            existing=db.scalar(lookup)
            if existing is not None:
                return existing.handle,False
    # Unusual conflicting reservations should not leave an invalid account;
    # fail closed instead of returning an unreserved username.
    raise RuntimeError("Unable to initialize workspace username")
