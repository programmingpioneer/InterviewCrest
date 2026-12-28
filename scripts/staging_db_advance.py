"""One-time, owner-approved TiDB staging advancement, isolated from web runtime.

Run only with --approve-staging. Exact 0018 empty baseline required; no auto-retry.
Password enters a masked local dialog and never enters command line/output/files.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import tempfile

import certifi
from alembic.runtime.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import URL
from app.core.config import Settings
from app.core.staging_db import (_verify_tls, current_revision,
    STAGING_RUNTIME_USER, prepare_runtime_engine, verify_staging_database)
from app.db.models import Base, Category
from app.db.session import build_engine, build_session_factory
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from scripts.seed_staging_roles import seed_roles
from scripts.staging_db_bootstrap import (HOST, PORT, DATABASE, ROOT_USER, _script,
        is_tidb_version, render_mysql_upgrade)

RESULT = Path(tempfile.gettempdir()) / "ic-tidb-stage-advance-result.json"
CREDENTIAL_TARGET = "InterviewCrest/staging/TiDB/ic_runtime"
APPROVED = {
    ("0018","0019"): ({"welcome_mail_jobs"},{"ix_welcome_mail_due"}),
    ("0019","0020"): ({"google_identity_links","google_login_attempts"},
                      {"ix_google_login_attempts_expires_at"}),
    ("0020","0021"): ({"workspace_media_objects"},
                      {"ix_media_user_kind_state","ix_media_cleanup"}),
}


class AdvanceError(RuntimeError):
    """Known safe diagnostic; never return arbitrary provider strings."""


def qtable(name):
    if not re.fullmatch(r"[a-z_][a-z0-9_]*",name):
        raise AdvanceError("Unexpected SQL identifier")
    return f"`{DATABASE}`.`{name}`"


def build_plan():
    """Compile migration source offline; allow only eight approved additive DDL statements."""
    if current_revision()!="0021":raise AdvanceError("Unapproved migration head")
    raw=render_mysql_upgrade(starting_rev="0018")
    segments=re.split(r"-- Running upgrade ([0-9]+) -> ([0-9]+)\s*",raw)
    if len(segments)!=10 or segments[0].strip():raise AdvanceError("Unexpected rendered migration plan")
    groups=[]
    for i in range(1,len(segments),3):
        old,new,body=segments[i:i+3]
        table_names,index_names=APPROVED.get((old,new),(set(),set()))
        tables=set(); indexes=set(); ddls=[]; stamps=[]
        for stmt in body.split(";"):
            stmt=stmt.strip()
            if not stmt:continue
            table=re.match(r"CREATE TABLE ([a-z_][a-z0-9_]*) \(",stmt)
            index=re.match(r"CREATE INDEX ([a-z_][a-z0-9_]*) ON ([a-z_][a-z0-9_]*) \(",stmt)
            if table and table.group(1) in table_names and table.group(1) not in tables:
                name=table.group(1); tables.add(name)
                stmt=stmt.replace("CREATE TABLE "+name,"CREATE TABLE "+qtable(name),1)
                refs=re.findall(r"REFERENCES ([a-z_][a-z0-9_]*) \(",stmt)
                if set(refs)-{"users"}:raise AdvanceError("Unexpected relationship target")
                stmt=re.sub(r"REFERENCES (users) \(",lambda m:"REFERENCES "+qtable(m.group(1))+" (",stmt)
                ddls.append(stmt)
            elif index and index.group(1) in index_names and index.group(2) in tables and index.group(1) not in indexes:
                indexes.add(index.group(1))
                ddls.append(stmt.replace(" ON "+index.group(2)+" "," ON "+qtable(index.group(2))+" ",1))
            elif stmt==f"UPDATE alembic_version SET version_num='{new}' WHERE alembic_version.version_num = '{old}'":
                stamps.append(stmt)
            else:
                raise AdvanceError("Unexpected rendered SQL; no migration performed")
        if (tables,indexes,len(stamps))!=(table_names,index_names,1):
            raise AdvanceError("Incomplete approved migration plan")
        groups.append((old,new,tuple(ddls)))
    if [(old,new) for old,new,_ in groups]!=list(APPROVED):raise AdvanceError("Unexpected revision sequence")
    return groups


def expected_inventory(revision):
    """Rehearse historical revisions against disposable in-memory SQLite only."""
    script=_script()
    engine=create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as conn:
            opts={"fn":lambda rev,ctx:script._upgrade_revs(revision,rev),
                  "transaction_per_migration":True,"target_metadata":Base.metadata}
            ctx=MigrationContext.configure(connection=conn,opts=opts)
            with Operations.context(ctx),ctx.begin_transaction():
                ctx.run_migrations()
            schema=inspect(conn)
            tables={}
            checks=set()
            for name in schema.get_table_names():
                tables[name]={
                    "columns":[c["name"] for c in schema.get_columns(name)],
                    "pk":tuple(schema.get_pk_constraint(name).get("constrained_columns") or ()),
                    "unique":{tuple(x["column_names"]) for x in schema.get_unique_constraints(name)},
                    "indexes":{x["name"]:tuple(x["column_names"]) for x in schema.get_indexes(name)},
                    "fk":{fk_signature(f) for f in schema.get_foreign_keys(name)},
                }
                checks.update(c["name"] for c in schema.get_check_constraints(name))
            return {"tables":tables,"checks":checks}
    finally:engine.dispose()


def fk_signature(f):
    action=(f.get("options") or {}).get("ondelete") or "RESTRICT"
    action=action.upper()
    if action=="NO ACTION":action="RESTRICT"
    return (tuple(f["constrained_columns"]),f["referred_table"],
            tuple(f["referred_columns"]),action)


def revision_of(conn):
    return conn.execute(text("SELECT version_num FROM "+qtable("alembic_version"))).scalar_one()


def verify_inventory(conn,expected,*,new_tables=()):
    schema=inspect(conn)
    tables=set(schema.get_table_names(schema=DATABASE))
    if tables!=set(expected["tables"]) or schema.get_view_names(schema=DATABASE):
        raise AdvanceError("Unexpected schema table/view inventory; stop")
    checks=set(conn.execute(text(
        "SELECT constraint_name FROM information_schema.check_constraints WHERE constraint_schema=:schema"),
        {"schema":DATABASE}).scalars())
    if checks!=expected["checks"]:
        raise AdvanceError("CHECK constraint inventory mismatch; stop")
    if conn.execute(text("SELECT @@GLOBAL.tidb_enable_check_constraint")).scalar_one() not in (1,"1","ON","on"):
        raise AdvanceError("CHECK enforcement disabled; stop")
    for name in new_tables:
        exp=expected["tables"][name]
        if [c["name"] for c in schema.get_columns(name,schema=DATABASE)]!=exp["columns"]:
            raise AdvanceError("New table column inventory mismatch")
        if tuple(schema.get_pk_constraint(name,schema=DATABASE).get("constrained_columns") or ())!=exp["pk"]:
            raise AdvanceError("New table primary key mismatch")
        idx=schema.get_indexes(name,schema=DATABASE)
        actual_idx={x["name"]:tuple(x["column_names"]) for x in idx}
        if any(actual_idx.get(key)!=cols for key,cols in exp["indexes"].items()):
            raise AdvanceError("New table index mismatch")
        actual_unique={tuple(x["column_names"]) for x in schema.get_unique_constraints(name,schema=DATABASE)}
        actual_unique.update(tuple(x["column_names"]) for x in idx if x.get("unique"))
        if not exp["unique"]<=actual_unique:
            raise AdvanceError("New table unique constraint mismatch")
        fks=schema.get_foreign_keys(name,schema=DATABASE)
        if any(f.get("referred_schema") not in (None,DATABASE) for f in fks) or {fk_signature(f) for f in fks}!=exp["fk"]:
            raise AdvanceError("New table foreign key mismatch")


def preflight(conn,baseline):
    _verify_tls(conn)
    if conn.engine.url.host!=HOST or conn.engine.url.port!=PORT or conn.engine.url.database!=DATABASE or conn.engine.url.username!=ROOT_USER:
        raise AdvanceError("Wrong migration connection target")
    if conn.execute(text("SELECT DATABASE()")).scalar_one()!=DATABASE:
        raise AdvanceError("Wrong database")
    if conn.execute(text("SELECT CURRENT_USER()")).scalar_one().rsplit("@",1)[0]!=ROOT_USER:
        raise AdvanceError("Wrong migration identity")
    if not is_tidb_version(conn.execute(text("SELECT VERSION()")).scalar_one()):
        raise AdvanceError("Wrong database engine")
    if revision_of(conn)!="0018":raise AdvanceError("Expected exact previous revision 0018")
    if len(baseline["tables"])!=33 or len(baseline["checks"])!=28:
        raise AdvanceError("Unexpected local baseline")
    verify_inventory(conn,baseline)
    empty=0
    for name in sorted(baseline["tables"]):
        if name=="alembic_version":continue
        if conn.execute(text("SELECT COUNT(*) FROM "+qtable(name))).scalar_one()!=0:
            raise AdvanceError("Existing application rows detected; backup review required before migration")
        empty+=1
    return empty


def export_empty_schema(conn,baseline):
    """Local schema-only snapshot; all application tables already checked empty."""
    names=set(baseline["tables"])
    order=["alembic_version"]+[t.name for t in Base.metadata.sorted_tables if t.name in names]
    if set(order)!=names or len(order)!=len(names):raise AdvanceError("Backup ordering mismatch")
    chunks=["-- Schema-only staging snapshot; restore into a separate approved empty schema.",
            "-- All 32 application tables were verified empty; no credentials or user data."]
    for table in order:
        row=conn.exec_driver_sql("SHOW CREATE TABLE "+qtable(table)).one()
        ddl=row[1]
        if row[0]!=table or not ddl.startswith("CREATE TABLE "):
            raise AdvanceError("Schema export mismatch")
        chunks.append(ddl.rstrip(";")+";")
    chunks.append("INSERT INTO alembic_version (version_num) VALUES ('0018');")
    data=("\n\n".join(chunks)+"\n").encode("utf-8")
    folder=Path(tempfile.mkdtemp(prefix="ic-tidb-empty-schema-"))
    backup=folder/"schema.sql"
    backup.write_bytes(data)
    digest=hashlib.sha256(data).hexdigest()
    if backup.read_bytes()!=data or data.count(b"CREATE TABLE ")!=len(names):
        raise AdvanceError("Local schema export integrity mismatch")
    (folder/"manifest.json").write_text(json.dumps({"revision":"0018","tables":len(names),
         "checks":len(baseline["checks"]),"sha256":digest,"application_rows":0}),encoding="utf-8")
    return digest


def apply_group(conn,group,*,verify):
    old,new,ddls=group
    for stmt in ddls:
        conn.exec_driver_sql(stmt)
    # TiDB DDL is not transactional. No revision stamp before verification.
    verify(conn,new)
    outcome=conn.execute(text("UPDATE "+qtable("alembic_version")+
        " SET version_num=:new WHERE version_num=:old"),{"new":new,"old":old})
    if outcome.rowcount!=1:raise AdvanceError("Revision stamp did not update exactly one row")
    conn.commit()
    if revision_of(conn)!=new:raise AdvanceError("Revision stamp verification failed")


def _winapi():
    import ctypes
    from ctypes import wintypes as w
    class Credential(ctypes.Structure):
        _fields_=[("Flags",w.DWORD),("Type",w.DWORD),("TargetName",w.LPWSTR),
            ("Comment",w.LPWSTR),("LastWritten",w.FILETIME),("CredentialBlobSize",w.DWORD),
            ("CredentialBlob",ctypes.POINTER(ctypes.c_ubyte)),("Persist",w.DWORD),
            ("AttributeCount",w.DWORD),("Attributes",ctypes.c_void_p),
            ("TargetAlias",w.LPWSTR),("UserName",w.LPWSTR)]
    api=ctypes.WinDLL("Advapi32",use_last_error=True)
    ptr=ctypes.POINTER(Credential)
    api.CredReadW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.POINTER(ptr)]
    api.CredReadW.restype=w.BOOL
    api.CredWriteW.argtypes=[ptr,w.DWORD]
    api.CredWriteW.restype=w.BOOL
    api.CredFree.argtypes=[ctypes.c_void_p]
    api.CredFree.restype=None
    return ctypes,Credential,api


def read_runtime_password():
    """Return only to authorized local caller memory; never display or log."""
    c,Credential,api=_winapi()
    ptr=c.POINTER(Credential)()
    if not api.CredReadW(CREDENTIAL_TARGET,1,0,c.byref(ptr)):
        if c.get_last_error()==1168:return None
        raise AdvanceError("Windows credential store unavailable")
    try:
        value=ptr.contents
        if value.UserName!=STAGING_RUNTIME_USER:
            raise AdvanceError("Windows credential store identity mismatch")
        return c.string_at(value.CredentialBlob,value.CredentialBlobSize).decode("utf-16-le")
    finally:api.CredFree(ptr)


def save_runtime_password(password):
    c,Credential,api=_winapi()
    if read_runtime_password() is not None:raise AdvanceError("Existing protected runtime credential; do not overwrite")
    data=password.encode("utf-16-le")
    blob=(c.c_ubyte*len(data)).from_buffer_copy(data)
    value=Credential(Type=1,TargetName=CREDENTIAL_TARGET,Comment="Dedicated InterviewCrest staging TiDB",
          CredentialBlobSize=len(data),CredentialBlob=blob,Persist=2,UserName=STAGING_RUNTIME_USER)
    try:
        if not api.CredWriteW(c.byref(value),0):raise AdvanceError("Protected runtime credential storage failed")
        if read_runtime_password()!=password:raise AdvanceError("Protected credential readback failed")
    finally:c.memset(blob,0,len(data))


def ensure_runtime_absent(conn):
    # TiDB Starter may prohibit inspecting other SQL users, even for root.
    # First try a scalar count for this exact account (never retrieve passwords).
    try:
        count=conn.execute(text("SELECT COUNT(*) FROM mysql.user WHERE User=:account"),
                           {"account":STAGING_RUNTIME_USER}).scalar_one()
    except Exception:
        pass
    else:
        if count==0:return True
        raise AdvanceError("Runtime SQL user already exists; no rotation or overwrite")
    try:
        conn.execute(text(f"SHOW GRANTS FOR '{STAGING_RUNTIME_USER}'@'%'")).all()
    except Exception as exc:
        args=getattr(getattr(exc,"orig",None),"args",())
        if args and args[0]==1141:return True
        # The owner has explicitly approved strict CREATE USER (no IF NOT
        # EXISTS). If user inventory is restricted, this action itself rejects
        # a collision and is never followed by ALTER USER or a retry.
        return False
    raise AdvanceError("Runtime SQL user already exists; no rotation or overwrite")


def report(stage,**fields):
    RESULT.write_text(json.dumps({"stage":stage,**fields}),encoding="utf-8")
    print(stage,flush=True)


def run(password):
    plan=build_plan()
    inventories={v:expected_inventory(v) for v in ("0018","0019","0020","0021")}
    if read_runtime_password() is not None:raise AdvanceError("Existing protected runtime credential; stop for review")
    url=URL.create("mysql+pymysql",username=ROOT_USER,password=password,host=HOST,port=PORT,database=DATABASE)
    password=None
    engine=build_engine(Settings("staging","https://staging.example.invalid","",url.render_as_string(hide_password=False)),certifi.where())
    try:
        with engine.connect() as conn:
            empty=preflight(conn,inventories["0018"])
            absence=ensure_runtime_absent(conn)
            if not absence:report("runtime_inventory_restricted_strict_create_only")
            digest=export_empty_schema(conn,inventories["0018"])
            report("backup_verified",revision="0018",tables=33,checks=28,empty_application_tables=empty,schema_sha256=digest)
            conn.rollback()
            for group in plan:
                old,new,_=group
                if revision_of(conn)!=old:raise AdvanceError("Unexpected revision before migration")
                def verify(c,rev):
                    verify_inventory(c,inventories[rev],new_tables=APPROVED[(old,new)][0])
                report("applying_"+new)
                apply_group(conn,group,verify=verify)
                report("verified_"+new,revision=new,tables=len(inventories[new]["tables"]),checks=len(inventories[new]["checks"]))
            ensure_runtime_absent(conn)
            runtime_password=secrets.token_urlsafe(36)
            save_runtime_password(runtime_password)
            create_runtime_user(conn,runtime_password)
        verify_and_seed(runtime_password,digest)
    finally:engine.dispose()


def create_runtime_user(conn,password):
    # SQLAlchemy text compiler escapes the literal '%' host for PyMySQL and
    # binds only the secret; strict CREATE never overwrites an account.
    conn.execute(text(f"CREATE USER '{STAGING_RUNTIME_USER}'@'%' IDENTIFIED BY :password"),
                 {"password":password})
    conn.execute(text(f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{DATABASE}`.* TO '{STAGING_RUNTIME_USER}'@'%'"))
    conn.commit()


def verify_and_seed(runtime_password,digest):
    report("runtime_grant_created")
    runtime_url=URL.create("mysql+pymysql",username=STAGING_RUNTIME_USER,password=runtime_password,
                           host=HOST,port=PORT,database=DATABASE)
    runtime_password=None
    runtime=prepare_runtime_engine(runtime_url.render_as_string(hide_password=False),certifi.where())
    try:
        ready=verify_staging_database(runtime)
        report("runtime_tls_verified",**ready)
        if len(GUEST_ROLE_NAMES)!=12:raise AdvanceError("Unexpected seed catalog")
        factory=build_session_factory(runtime)
        inserted=seed_roles(factory)
        with factory() as db:
            actual={x.slug:x.name for x in db.scalars(select(Category)).all()}
        if inserted!=12 or actual!=GUEST_ROLE_NAMES:raise AdvanceError("Role catalog verification failed")
        if seed_roles(factory)!=0:raise AdvanceError("Role seed idempotency failed")
        report("complete",**ready,role_count=len(actual),inserted=inserted,seed_idempotent=True,
               schema_backup_sha256=digest,credential_stored=True,release_hold=True)
    finally:runtime.dispose()


def resume_runtime_only(password):
    # Explicit recovery only after all three additive revision stamps succeeded.
    # Never replay migrations; require a prior verified empty-schema export.
    candidates=sorted(Path(tempfile.gettempdir()).glob("ic-tidb-empty-schema-*/manifest.json"),
                      key=lambda f:f.stat().st_mtime,reverse=True)
    if not candidates:raise AdvanceError("Verified baseline export not found")
    manifest=json.loads(candidates[0].read_text(encoding="utf-8"))
    snapshot=candidates[0].parent/"schema.sql"
    digest=hashlib.sha256(snapshot.read_bytes()).hexdigest()
    if (manifest.get("revision"),manifest.get("tables"),manifest.get("checks"),manifest.get("application_rows"),manifest.get("sha256"))!=("0018",33,28,0,digest):
        raise AdvanceError("Prior baseline export failed integrity check")
    runtime_password=read_runtime_password()
    if not runtime_password:raise AdvanceError("Protected generated runtime credential absent")
    url=URL.create("mysql+pymysql",username=ROOT_USER,password=password,host=HOST,port=PORT,database=DATABASE)
    password=None
    engine=build_engine(Settings("staging","https://staging.example.invalid","",url.render_as_string(hide_password=False)),certifi.where())
    try:
        with engine.connect() as conn:
            _verify_tls(conn)
            if conn.execute(text("SELECT DATABASE()")).scalar_one()!=DATABASE or conn.execute(text("SELECT CURRENT_USER()")).scalar_one().rsplit("@",1)[0]!=ROOT_USER:
                raise AdvanceError("Unexpected staging target or migration identity")
            if not is_tidb_version(conn.execute(text("SELECT VERSION()")).scalar_one()) or revision_of(conn)!="0021":
                raise AdvanceError("Expected verified 0021 staging database")
            inventory=expected_inventory("0021")
            verify_inventory(conn,inventory,new_tables=set().union(*(tables for tables,_ in APPROVED.values())))
            for name in inventory["tables"]:
                if name!="alembic_version" and conn.execute(text("SELECT COUNT(*) FROM "+qtable(name))).scalar_one()!=0:
                    raise AdvanceError("Unexpected application data; stop for review")
            ensure_runtime_absent(conn)
            report("runtime_only_preflight_verified",revision="0021",tables=37,checks=33)
            create_runtime_user(conn,runtime_password)
        verify_and_seed(runtime_password,digest)
    finally:engine.dispose()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-staging",action="store_true")
    parser.add_argument("--resume-runtime-only",action="store_true")
    args=parser.parse_args()
    if not args.approve_staging:
        print("Blocked: explicit dedicated staging migration approval required");return 1
    import tkinter as tk
    from tkinter import simpledialog
    root=tk.Tk();root.withdraw();root.attributes("-topmost",True)
    report("waiting_for_password")
    password=simpledialog.askstring("InterviewCrest | authorized staging only",
           "Enter the EXISTING TiDB password for interviewcrest-staging root. It is only used in memory for this approved migration. Do not enter any other project's password.",show="*",parent=root)
    root.destroy()
    if not password:
        report("cancelled");return 1
    try:
        (resume_runtime_only if args.resume_runtime_only else run)(password);return 0
    except AdvanceError as exc:
        report("blocked",message=str(exc));return 1
    except Exception as exc:
        args=getattr(getattr(exc,"orig",None),"args",())
        report("stopped",kind=type(exc).__name__,code=args[0] if args and isinstance(args[0],int) else None)
        return 1
    finally:password=None


if __name__=="__main__":raise SystemExit(main())
