import os
from alembic import context
from app.core.config import load_settings
from app.db.session import build_engine
from app.db.models import Base

if context.is_offline_mode():
    raise RuntimeError("Offline migration generation is not configured")
settings = load_settings()
if settings.environment != "test":
    raise RuntimeError("Migration execution restricted to test environment pending approval")
from sqlalchemy.engine import make_url
from pathlib import Path
import tempfile
url = make_url(settings.database_url)
if url.drivername != "sqlite" or not url.database or not Path(url.database).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve()):
    raise RuntimeError("Only disposable SQLite databases under the system temp directory are permitted")
engine = build_engine(settings, os.getenv("IC_DATABASE_CA_FILE", ""))
try:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
finally:
    engine.dispose()
