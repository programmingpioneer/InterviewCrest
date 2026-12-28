"""Staging configuration boundary. Never starts a server, connects or migrates."""
from dataclasses import dataclass, field
from ipaddress import ip_address
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit
import re
import ssl

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.engine import make_url
from app.core.config import Settings
from app.db.session import build_engine


@dataclass(frozen=True)
class StagingSettings:
    settings: Settings
    otp_secret: bytes = field(repr=False)
    ca_file: str = field(repr=False)
    brevo_key: str = field(repr=False)
    sender: str = field(repr=False)


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "")
    if not value or value != value.strip() or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"{name}: missing or invalid value")
    return value


def load_staging_settings(env: Mapping[str, str]) -> StagingSettings:
    """Validate without contacting DNS, database, or mail services."""
    mode = _required(env, "IC_ENV")
    if mode != "staging":
        raise ValueError("IC_ENV: explicit staging mode required; release HOLD")
    base = _required(env, "IC_BASE_URL")
    try:
        parsed = urlsplit(base)
        host = parsed.hostname
        # Public staging uses a hostname; no IP/loopback or embedded credentials.
        try:
            ip_address(host or "")
            host = None
        except ValueError:
            pass
        if (parsed.scheme != "https" or not host or "." not in host
                or host.lower().rstrip(".").endswith((".localhost", ".local"))
                or not re.fullmatch(r"[A-Za-z0-9.-]+", host)
                or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 443) or parsed.path not in ("", "/")
                or parsed.query or parsed.fragment or "?" in base or "#" in base
                or base != f"https://{parsed.netloc}{parsed.path}"):
            raise ValueError()
    except ValueError:
        raise ValueError("IC_BASE_URL: HTTPS staging hostname required") from None
    secret = _required(env, "IC_SECRET_KEY")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", secret):
        raise ValueError("IC_SECRET_KEY: 32 random bytes encoded as hex required")
    key_bytes = bytes.fromhex(secret)
    if len(set(key_bytes)) < 2:
        raise ValueError("IC_SECRET_KEY: non-trivial random key required")
    database = _required(env, "IC_DATABASE_URL")
    try:
        url = make_url(database)
        if (url.drivername != "mysql+pymysql" or not url.host or not url.database
                or not url.username or not url.password or url.query or "?" in database
                or (url.port is not None and not 1 <= url.port <= 65535)):
            raise ValueError()
    except Exception:
        raise ValueError("IC_DATABASE_URL: explicit MySQL-compatible connection without URL options required") from None
    ca_file = _required(env, "IC_DATABASE_CA_FILE")
    try:
        if not Path(ca_file).is_file():
            raise ValueError()
        tls = ssl.create_default_context(cafile=ca_file)
        if not tls.check_hostname or tls.verify_mode != ssl.CERT_REQUIRED:
            raise ValueError()
    except (OSError, ValueError):
        raise ValueError("IC_DATABASE_CA_FILE: readable trusted CA bundle required") from None
    brevo_key = _required(env, "IC_BREVO_API_KEY")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", brevo_key):
        raise ValueError("IC_BREVO_API_KEY: invalid key format")
    sender = _required(env, "IC_EMAIL_FROM")
    try:
        sender = validate_email(sender, check_deliverability=False).normalized
    except EmailNotValidError:
        raise ValueError("IC_EMAIL_FROM: valid sender address required") from None
    return StagingSettings(Settings("staging", base.rstrip("/"), secret, database),
                           key_bytes, ca_file, brevo_key, sender)


def local_staging_workspace_allowed(base_url):
    """Explicit loopback trial only; never a hosted/production exception."""
    import os
    return (base_url=="http://localhost:8778" and os.name=="nt"
        and os.environ.get("IC_ENV","development") in {"development","test"}
        and os.environ.get("RENDER","").strip().lower()!="true")


def prepare_staging_database(config: StagingSettings):
    """Create a lazy engine only; do not connect, run migrations or seed data."""
    if config.settings.environment != "staging":
        raise ValueError("IC_ENV: explicit staging mode required")
    try:
        return build_engine(config.settings, config.ca_file)
    except Exception:
        raise ValueError("Staging database engine configuration failed") from None
