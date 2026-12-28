"""VS Code local workspace with real dedicated staging providers, never hosted.
Only localhost:8778, real registration, Windows Credential Manager secrets.
No public deploy, no automatic migrations, no automatic signup/mail send.
"""
import argparse
import os
import secrets
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.engine import URL
import certifi
from app.core.staging import local_staging_workspace_allowed
from app.core.staging_db import (prepare_runtime_engine,verify_staging_database,hosted_target,
    STAGING_HOST,STAGING_RUNTIME_USER,STAGING_DATABASE,STAGING_PORT)
from app.db.models import Category
from app.db.session import build_session_factory
from app.integrations.staging_mail import BrevoStagingMailer
from app.integrations.staging_media import StagingMediaStore
from app.integrations.google_oidc import GoogleOIDC
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.staging_product import build_staging_product
from scripts.staging_db_advance import read_runtime_password
from scripts.staging_provider_keys import read_protected,save_protected,r2_client
from scripts.google_local_trial import load_client
from scripts.staging_brevo_smoke import SENDER
from scripts.staging_r2_smoke import ENDPOINT, BUCKET

ORIGIN="http://localhost:8778"
def local_oauth_client(client_file):
    if client_file is not None:return load_client(client_file)
    # Match the existing approved local project and exact callback, never choose
    # an unrelated downloaded client. Ambiguous valid clients require --client-file.
    candidates=[]
    for path in (Path.home()/"Downloads").glob("client_secret_*.json"):
        try:candidates.append(load_client(path))
        except ValueError:continue
    if len({(c.client_id,c.secret) for c in candidates})!=1:
        raise ValueError("Specify the approved Google client file")
    return candidates[0]

def populate_local_environment(client_file,check=False):
    """Local-only bridge: protected Windows values populate this process, never disk or stdout."""
    env=os.environ
    for key,value in {
        "IC_STAGING_DB_HOST":STAGING_HOST,"IC_STAGING_DB_PORT":str(STAGING_PORT),
        "IC_STAGING_DB_NAME":STAGING_DATABASE,"IC_STAGING_DB_USER":STAGING_RUNTIME_USER,
        "IC_DATABASE_CA_FILE":certifi.where(),"IC_R2_ENDPOINT":ENDPOINT,"IC_R2_BUCKET":BUCKET,
        "IC_EMAIL_FROM":SENDER,"IC_STAGING_EMAIL_FROM":SENDER,
        "IC_GOOGLE_REDIRECT_URI":ORIGIN+"/api/v1/auth/google/callback",
    }.items():env.setdefault(key,value)
    if not env.get("IC_DATABASE_URL"):
        password=read_runtime_password()
        if not password:raise ValueError()
        target=hosted_target(env)
        env["IC_DATABASE_URL"]=URL.create("mysql+pymysql",username=target.user,password=password,
            host=target.host,port=target.port,database=target.database).render_as_string(hide_password=False)
    def pair(a,b,loader):
        if bool(env.get(a))!=bool(env.get(b)):raise ValueError("Incomplete paired provider configuration")
        if not env.get(a):
            first,second=loader()
            if not first or not second:raise ValueError("Provider configuration unavailable")
            env[a]=first;env[b]=second
    def r2_values():
        values=read_protected("r2") or {}
        return values.get("access"),values.get("secret")
    pair("IC_R2_ACCESS_KEY_ID","IC_R2_SECRET_ACCESS_KEY",r2_values)
    if not env.get("IC_BREVO_API_KEY"):
        values=read_protected("brevo") or {}
        if not values.get("key"):raise ValueError()
        env["IC_BREVO_API_KEY"]=values["key"]
    def google_values():
        client=local_oauth_client(client_file)
        return client.client_id,client.secret
    pair("IC_GOOGLE_CLIENT_ID","IC_GOOGLE_CLIENT_SECRET",google_values)
    if not env.get("IC_SECRET_KEY"):
        bundle=read_protected("runtime") if not check else None
        if bundle is None:
            bundle={"secret":secrets.token_hex(32)}
            if not check:save_protected("runtime",bundle)
        env["IC_SECRET_KEY"]=bundle["secret"]
    if len(bytes.fromhex(env["IC_SECRET_KEY"]))!=32:raise ValueError()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-file",type=Path,default=None)
    parser.add_argument("--check",action="store_true",help="Read-only provider verification; do not start server")
    args=parser.parse_args()
    if not local_staging_workspace_allowed(ORIGIN):
        print("Blocked: local Windows development only. Release HOLD.");return 1
    engine=s3=None
    try:
        addresses=()  # Owner-approved normal registration; OTPs still queued, throttled and verified.
        populate_local_environment(args.client_file,args.check)
        env=os.environ
        target=hosted_target(env)
        engine=prepare_runtime_engine(env["IC_DATABASE_URL"],env["IC_DATABASE_CA_FILE"],target)
        evidence=verify_staging_database(engine,target)
        factory=build_session_factory(engine)
        with factory() as db:
            roles=set(db.scalars(select(Category.slug)).all())
            if not set(GUEST_ROLE_NAMES)<=roles:raise ValueError()
        if env["IC_EMAIL_FROM"].casefold()!=env["IC_STAGING_EMAIL_FROM"].casefold():raise ValueError()
        if env["IC_GOOGLE_REDIRECT_URI"]!=ORIGIN+"/api/v1/auth/google/callback":raise ValueError()
        s3=r2_client(env["IC_R2_ACCESS_KEY_ID"],env["IC_R2_SECRET_ACCESS_KEY"],endpoint=env["IC_R2_ENDPOINT"])
        media=StagingMediaStore(s3,env["IC_R2_BUCKET"])
        s3.head_bucket(Bucket=env["IC_R2_BUCKET"])
        mailer=BrevoStagingMailer(env["IC_BREVO_API_KEY"],env["IC_EMAIL_FROM"],ORIGIN,addresses,allow_local_staging_workspace=True,open_registration=True)
        google=GoogleOIDC(env["IC_GOOGLE_CLIENT_ID"],env["IC_GOOGLE_CLIENT_SECRET"],ORIGIN)
        print(f"PASS: verified TiDB {evidence['revision']}, {evidence['tables']} tables, {len(roles)} roles; private R2 accessible.",flush=True)
        print("Brevo and Google adapters configured. No email sent by this check.",flush=True)
        if args.check:
            from fastapi.testclient import TestClient
            probe=build_staging_product(factory,bytes.fromhex(env['IC_SECRET_KEY']),ORIGIN,mailer,addresses,
                google_provider=google,guest_agents=None,media_store=media,start_worker=False,
                allow_local_staging_workspace=True,open_registration=True)
            # Do not enter lifespan: no worker, no sends or background mutations.
            client=TestClient(probe,base_url=ORIGIN)
            try:
                for path in ("/","/guest/setup","/register","/login"):
                    response=client.get(path)
                    if response.status_code!=200:raise ValueError()
                print("PASS: Home, Configure, Sign Up and Sign In render with real staging adapters; no worker started.",flush=True)
            finally:client.close()
            return 0
        secret=bytes.fromhex(env["IC_SECRET_KEY"])
        # Local Ollama only, no externally exposed model endpoint.
        os.environ.setdefault("IC_GUEST_OLLAMA_MODEL","qwen2.5:1.5b")
        from app.integrations.guest_agents import configured_agents,build_cloud_quota
        app=build_staging_product(factory,secret,ORIGIN,mailer,addresses,google_provider=google,
            guest_agents=configured_agents(quota=build_cloud_quota(factory,secret)),media_store=media,start_worker=True,allow_local_staging_workspace=True,open_registration=True)
        from app.integrations.groq_voice import configure_voice
        app.state.cloud_voice_provider=configure_voice(factory,secret,hosted=os.getenv('IC_ENV')!='development')
        from app.integrations.studio_voice import WindowsStudioVoice,VoiceUnavailable
        try:app.state.studio_voice_provider=WindowsStudioVoice()
        except VoiceUnavailable:pass
        import uvicorn
        print("InterviewCrest VS Code staging workspace: "+ORIGIN+"/",flush=True)
        print("Loopback only; Ctrl+C stops. Release HOLD.",flush=True)
        from scripts.mobile_staging_bridge import start_mobile_bridge
        stop_mobile=start_mobile_bridge()
        try:
            uvicorn.run(app,host="127.0.0.1",port=8778,proxy_headers=False,access_log=False,log_level="warning")
        finally:
            stop_mobile()
        return 0
    except KeyboardInterrupt:return 0
    except Exception:
        print("Staging workspace blocked; check protected provider credentials, role catalog and localhost Google callback. No fallback to production.",flush=True)
        return 1
    finally:
        if s3 is not None:s3.close()
        if engine is not None:engine.dispose()

if __name__=="__main__":raise SystemExit(main())
