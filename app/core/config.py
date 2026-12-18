"""V2 configuration foundation. Legacy application is not wired to this yet."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

@dataclass(frozen=True)
class Settings:
    environment: str
    base_url: str
    secret_key: str = field(repr=False)
    database_url: str = field(repr=False)

def load_settings() -> Settings:
    env = os.getenv("IC_ENV", "development")
    if env not in {"development", "test", "production"}:
        raise ValueError("Invalid IC_ENV")
    base = os.getenv("IC_BASE_URL", "http://127.0.0.1:8765")
    secret = os.getenv("IC_SECRET_KEY", "")
    database = os.getenv("IC_DATABASE_URL", "")
    parsed = urlsplit(base)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in {"", "/"}:
        raise ValueError("Invalid IC_BASE_URL")
    if env == "production":
        if parsed.scheme != "https":
            raise ValueError("Production requires HTTPS")
        if len(secret) < 32:
            raise ValueError("Production requires a strong secret")
        if not database.startswith("mysql+pymysql://"):
            raise ValueError("Production requires configured MySQL-compatible database")
    return Settings(env, base, secret, database)
