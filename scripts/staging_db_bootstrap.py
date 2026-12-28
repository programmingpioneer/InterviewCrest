"""Owner-approved one-time staging migration. No production/runtime activation."""
from io import StringIO
from pathlib import Path
import json
import re
import tempfile
from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.runtime.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import CheckConstraint, inspect, text
from sqlalchemy.engine import URL
from app.db.models import Base
from app.core.config import Settings
from app.db.session import build_engine

HOST = "gateway01.ap-southeast-1.prod.aws.tidbcloud.com"
PORT = 4000
DATABASE = "interviewcrest_staging"
ROOT_USER = "3ecbfLUTjzJ6pdp.root"
ROOT = Path(__file__).resolve().parents[1]
RESULT = Path(tempfile.gettempdir()) / "ic-staging-db-bootstrap-result.json"


class StagingBootstrapError(RuntimeError):
    pass


def is_tidb_version(version):
    # TiDB Cloud VERSION() includes the engine name; TIDB_VERSION() is a
    # multiline build report and may not name TiDB at all.
    return isinstance(version,str) and bool(re.fullmatch(
        r"[0-9]+\.[0-9]+\.[0-9]+-TiDB-v[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?",version))


def _script():
    config=Config(str(ROOT/"alembic.ini"))
    config.set_main_option("script_location",str(ROOT/"migrations"))
    return ScriptDirectory.from_config(config)


def _migration_options(script):
    return {"fn":lambda rev,ctx:script._upgrade_revs("head",rev),
            "transaction_per_migration":True,"target_metadata":Base.metadata}


def render_mysql_upgrade(*,starting_rev=None):
    """Render review-only SQL from a known revision; never connect or apply."""
    script=_script()
    out=StringIO()
    opts=dict(_migration_options(script),as_sql=True,output_buffer=out)
    if starting_rev is not None:
        if script.get_revision(starting_rev) is None:
            raise StagingBootstrapError("Unknown starting revision")
        opts["starting_rev"]=starting_rev
    ctx=MigrationContext.configure(dialect_name="mysql",opts=opts)
    with Operations.context(ctx),ctx.begin_transaction():
        ctx.run_migrations()
    return out.getvalue()


def validate_check_inventory(actual):
    expected={c.name for t in Base.metadata.tables.values()
              for c in t.constraints if isinstance(c,CheckConstraint)}
    if set(actual)!=expected:
        raise StagingBootstrapError("CHECK constraint inventory differs; stop for review")
    return len(expected)


def migrate_empty_database(connection):
    dialect=connection.engine.dialect.name
    if dialect!="sqlite":
        url=connection.engine.url
        if (dialect!="mysql" or url.host!=HOST or url.port!=PORT or
                url.database!=DATABASE or url.username!=ROOT_USER):
            raise StagingBootstrapError("Unapproved staging database target")
        if connection.execute(text("SELECT DATABASE()")).scalar_one()!=DATABASE:
            raise StagingBootstrapError("Unexpected database")
        version=connection.execute(text("SELECT VERSION()")).scalar_one()
        if not is_tidb_version(version):
            raise StagingBootstrapError("Unexpected database engine")
        enabled=connection.execute(text("SELECT @@GLOBAL.tidb_enable_check_constraint")).scalar_one()
        if enabled not in (1,"1","ON","on"):
            raise StagingBootstrapError("TiDB CHECK constraints disabled; enable explicitly before migration")
    schema=inspect(connection)
    if schema.get_table_names() or schema.get_view_names():
        raise StagingBootstrapError("Target must be empty; never retry partial migrations automatically")
    script=_script()
    ctx=MigrationContext.configure(connection,opts=_migration_options(script))
    with Operations.context(ctx),ctx.begin_transaction():
        ctx.run_migrations()
    expected=set(Base.metadata.tables)|{"alembic_version"}
    if set(inspect(connection).get_table_names())!=expected:
        raise StagingBootstrapError("Table inventory differs; stop for review")
    if dialect!="sqlite":
        actual=connection.execute(text("SELECT constraint_name FROM information_schema.check_constraints WHERE constraint_schema=:schema"),{"schema":DATABASE}).scalars()
        validate_check_inventory(actual)
    version=connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    if version!=script.get_current_head():
        raise StagingBootstrapError("Migration revision differs; stop for review")
    return version


def main():
    """Prompt only on the owner's local PC. Never store or log the password."""
    import certifi
    import tkinter as tk
    from tkinter import simpledialog, messagebox
    root=tk.Tk()
    root.withdraw()
    root.attributes("-topmost",True)
    def report(status,**extra):
        RESULT.write_text(json.dumps({"status":status,**extra}),encoding="utf-8")
    report("waiting_for_password")
    password=simpledialog.askstring("InterviewCrest | secure staging",
        "Paste the newly generated TiDB password for interviewcrest-staging. It will only be used for this one setup.",show="*",parent=root)
    if not password:
        report("cancelled")
        root.destroy()
        return
    url=URL.create("mysql+pymysql",username=ROOT_USER,password=password,
                   host=HOST,port=PORT,database=DATABASE)
    password=None
    engine=None
    try:
        # Dry compilation before any network or database writes.
        sql=render_mysql_upgrade()
        if any(word in sql.upper() for word in ("DROP TABLE","DROP DATABASE","TRUNCATE","DELETE FROM")):
            raise StagingBootstrapError("Unexpected destructive SQL")
        engine=build_engine(Settings("staging","https://staging.example.invalid","",
            url.render_as_string(hide_password=False)),certifi.where())
        with engine.connect() as connection:
            db=connection.execute(text("SELECT DATABASE()")).scalar_one()
            version=connection.execute(text("SELECT VERSION()")).scalar_one()
            if db!=DATABASE:
                raise StagingBootstrapError("Incorrect database target")
            if not is_tidb_version(version):
                raise StagingBootstrapError("Unexpected database engine version")
            connection.rollback()
            report("connected_tls")
            if not messagebox.askyesno("InterviewCrest staging",
                "Secure TLS connection verified. Initialize ONLY the empty InterviewCrest staging schema with the existing migrations?",parent=root):
                report("connected_tls_migration_declined")
                return
            with connection.begin():
                revision=migrate_empty_database(connection)
                tables=len(inspect(connection).get_table_names())
            report("migrated",revision=revision,tables=tables)
            messagebox.showinfo("InterviewCrest staging",
                f"Database initialized. Revision {revision}; {tables} tables. No credential stored.",parent=root)
    except StagingBootstrapError as exc:
        report("blocked",message=str(exc))
        messagebox.showerror("InterviewCrest staging","Setup stopped; the assistant will inspect the safe status report.",parent=root)
    except Exception as exc:
        # Do not print provider/driver errors: they may contain secrets.
        code=getattr(getattr(exc,"orig",None),"args",())
        report("failed",kind=type(exc).__name__,code=code[0] if code and isinstance(code[0],int) else None)
        messagebox.showerror("InterviewCrest staging","Connection or migration failed. No password was stored.",parent=root)
    finally:
        if engine is not None:
            engine.dispose()
        root.destroy()


if __name__=="__main__":
    main()
