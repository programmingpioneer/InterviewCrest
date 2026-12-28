"""Fail-closed, read-only readiness for the one authorized staging instance."""
from pathlib import Path
from dataclasses import dataclass
import re
import ssl
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import CheckConstraint, inspect, text
from sqlalchemy.engine import make_url
from app.core.config import Settings
from app.db.models import Base
from app.db.session import build_engine

# Compatibility for explicit local maintenance scripts; hosted callers MUST supply a target.
from scripts.staging_local_identity import STAGING_HOST, STAGING_PORT, STAGING_DATABASE, STAGING_RUNTIME_USER
_RUNTIME_DML = {"SELECT", "INSERT", "UPDATE", "DELETE"}
_ROOT = Path(__file__).resolve().parents[2]


class StagingDatabaseError(RuntimeError):
    """Fixed redacted diagnostic; never include URLs, grants or driver details."""


@dataclass(frozen=True,repr=False)
class StagingTarget:
    host:str
    port:int
    database:str
    user:str

def local_target():
    return StagingTarget(STAGING_HOST,STAGING_PORT,STAGING_DATABASE,STAGING_RUNTIME_USER)

def hosted_target(env):
    from app.core.staging import _required
    try:
        host=_required(env,"IC_STAGING_DB_HOST")
        port=int(_required(env,"IC_STAGING_DB_PORT"))
        database=_required(env,"IC_STAGING_DB_NAME")
        user=_required(env,"IC_STAGING_DB_USER")
        if (not re.fullmatch(r"[A-Za-z0-9.-]+\.tidbcloud\.com",host) or not 1<=port<=65535
            or not re.fullmatch(r"interviewcrest_staging(?:_[a-z0-9_]+)?",database)
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.ic_runtime",user)):
            raise ValueError()
        return StagingTarget(host,port,database,user)
    except (ValueError,TypeError):
        raise StagingDatabaseError("Dedicated staging identity configuration required") from None

def validate_runtime_target(url,target=None):
    target=target or local_target()
    if (url.drivername != "mysql+pymysql" or url.host != target.host
            or url.port != target.port or url.database != target.database
            or url.username != target.user or not url.password or url.query):
        raise StagingDatabaseError("Use only the dedicated staging runtime account and schema")


def prepare_runtime_engine(database_url, ca_file, target=None):
    """Build the verified-TLS lazy engine; validate target before any connection."""
    try:
        url = make_url(database_url)
        validate_runtime_target(url,target)
        if not ca_file or not Path(ca_file).is_file():
            raise StagingDatabaseError("IC_DATABASE_CA_FILE: trusted CA bundle required")
        return build_engine(Settings("staging", "https://staging.example.invalid",
                                     "", database_url), ca_file)
    except StagingDatabaseError:
        raise
    except Exception:
        raise StagingDatabaseError("Staging database engine configuration failed") from None


def current_revision():
    config = Config(str(_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_ROOT / "migrations"))
    return ScriptDirectory.from_config(config).get_current_head()


def validate_schema_inventory(tables, checks):
    expected_tables = set(Base.metadata.tables) | {"alembic_version"}
    expected_checks = {c.name for t in Base.metadata.tables.values()
                       for c in t.constraints if isinstance(c, CheckConstraint)}
    if set(tables) != expected_tables:
        raise StagingDatabaseError("Staging table inventory differs from current models")
    if set(checks) != expected_checks:
        raise StagingDatabaseError("Staging CHECK constraint inventory differs from current models")


def validate_runtime_grants(grants,target=None):
    """Only direct schema DML grants and global login USAGE; reject unknown forms."""
    target=target or local_target()
    actual = set()
    for grant in grants:
        match = re.fullmatch(r"GRANT ([A-Za-z, ]+) ON (.+?) TO (.+)",
                             grant, flags=re.IGNORECASE)
        if not match:
            raise StagingDatabaseError("Unexpected runtime privileges or role assignment")
        privileges, scope, recipient = match.groups()
        identity = re.fullmatch(r"['`]?([^'`\s]+)['`]?@['`]?([^'`\s]+)['`]?", recipient)
        if not identity or identity.group(1) != target.user:
            raise StagingDatabaseError("Runtime grants do not match the dedicated identity")
        privileges = {p.strip().upper() for p in privileges.split(",")}
        if scope == "*.*" and privileges == {"USAGE"}:
            continue
        if scope.replace("`", "") != target.database + ".*" or not privileges <= _RUNTIME_DML:
            raise StagingDatabaseError("Runtime grants must be limited to staging schema DML")
        actual.update(privileges)
    if actual != _RUNTIME_DML:
        raise StagingDatabaseError("Runtime account is missing required schema DML privileges")


def _verify_tls(connection):
    # PyMySQL's active socket is a TLS SSLSocket after the authenticated
    # handshake; checking it avoids unreliable proxy-side status counters.
    sock = getattr(connection.connection.driver_connection, "_sock", None)
    if (not isinstance(sock, ssl.SSLSocket)
            or not sock.context.check_hostname
            or sock.context.verify_mode != ssl.CERT_REQUIRED
            or not sock.cipher() or not sock.getpeercert()):
        raise StagingDatabaseError("Authenticated verified TLS connection required")


def verify_staging_database(engine,target=None):
    """Read only identity, grants, revision and metadata; never migrate, seed or mutate."""
    target=target or local_target()
    validate_runtime_target(engine.url,target)
    try:
        with engine.connect() as conn:
            _verify_tls(conn)
            if conn.execute(text("SELECT DATABASE()")).scalar_one() != target.database:
                raise StagingDatabaseError("Unexpected staging database")
            identity = conn.execute(text("SELECT CURRENT_USER()")).scalar_one()
            if not isinstance(identity,str) or identity.rsplit("@",1)[0] != target.user:
                raise StagingDatabaseError("Unexpected staging runtime identity")
            version = conn.execute(text("SELECT VERSION()")).scalar_one()
            if not isinstance(version,str) or not re.fullmatch(
                r"[0-9]+\.[0-9]+\.[0-9]+-TiDB-v[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?",version):
                raise StagingDatabaseError("Unexpected database engine")
            validate_runtime_grants(conn.execute(text("SHOW GRANTS")).scalars(),target)
            if conn.execute(text("SELECT @@GLOBAL.tidb_enable_check_constraint")).scalar_one() not in (1,"1","ON","on"):
                raise StagingDatabaseError("Staging CHECK enforcement is disabled")
            revision = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            head = current_revision()
            if revision != head:
                safe_revision = revision if isinstance(revision,str) and re.fullmatch(r"[0-9A-Za-z_]{1,32}",revision) else "unknown"
                raise StagingDatabaseError(f"Staging migration revision {safe_revision} differs from required {head}; no automatic migration")
            schema = inspect(conn)
            tables = schema.get_table_names()
            if schema.get_view_names():
                raise StagingDatabaseError("Unexpected staging views")
            checks = list(conn.execute(text(
                "SELECT constraint_name FROM information_schema.check_constraints "
                "WHERE constraint_schema=:schema"), {"schema":target.database}).scalars())
            validate_schema_inventory(tables, checks)
            return {"revision":head,"tables":len(tables),"checks":len(checks)}
    except StagingDatabaseError:
        raise
    except Exception:
        raise StagingDatabaseError("Staging connection or read-only verification failed") from None
