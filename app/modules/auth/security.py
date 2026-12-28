"""Password and opaque session primitives; no default secrets."""
import hashlib
import secrets
import bcrypt

def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(password) < 12 or len(raw) > 72:
        raise ValueError("Password must have at least 12 characters and at most 72 UTF-8 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("ascii")

def verify_password(password: str, digest: str) -> bool:
    try:
        raw = password.encode("utf-8")
        if len(raw) > 72:
            return False
        return bcrypt.checkpw(raw, digest.encode("ascii"))
    except (ValueError, UnicodeError):
        return False

def new_session_token() -> str:
    return secrets.token_urlsafe(32)

def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def avatar_scope(token: str) -> str:
    # Non-authenticating avatar request scope; never accepted as a session credential.
    return hashlib.sha256(("interviewcrest:avatar-scope:v1:" + token).encode("utf-8")).hexdigest()[:32]


def scoped_avatar_url(token: str) -> str:
    return "/api/v1/auth/workspace-image/avatar?scope=" + avatar_scope(token)
