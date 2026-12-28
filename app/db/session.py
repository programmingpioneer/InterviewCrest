"""Explicit V2 database engine; no implicit connections or schema writes."""
from pathlib import Path
import ssl
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from app.core.config import Settings

def build_engine(settings: Settings, ca_file: str = ""):
    if not settings.database_url:
        raise ValueError("Database URL is required")
    url = make_url(settings.database_url)
    if url.drivername == "sqlite":
        if settings.environment not in {"development", "test"}:
            raise ValueError("SQLite is only allowed in local development or test")
        engine = create_engine(url)
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
        return engine
    if url.drivername != "mysql+pymysql":
        raise ValueError("Unsupported database driver")
    if url.query:
        raise ValueError("Database URL query options are not allowed")
    if not url.host or not url.database or not url.username or not url.password:
        raise ValueError("Incomplete database configuration")
    if ca_file and not Path(ca_file).is_file():
        raise ValueError("Database CA file not found")
    tls = ssl.create_default_context(cafile=ca_file or None)
    return create_engine(url, pool_pre_ping=True, pool_recycle=300,
                         hide_parameters=True, pool_size=5, max_overflow=0, pool_timeout=10,
                         connect_args={"ssl": tls, "connect_timeout": 10,
                                       "read_timeout": 15, "write_timeout": 15})

def build_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
