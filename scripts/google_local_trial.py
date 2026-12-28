"""Owner-authorized Google OAuth trial: loopback 8778/disposable SQLite only.

No live Brevo, no existing preview DB, no cloud deployment, no stored OAuth
credentials or tokens. The original downloaded client JSON is read in memory.
"""
from dataclasses import dataclass,field
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
import argparse,json,os,secrets,threading
from fastapi import Request
from fastapi.responses import HTMLResponse
from app.core.config import Settings
from app.db.models import Base
from app.db.session import build_engine,build_session_factory
from app.integrations.google_oidc import GoogleOIDC
from app.modules.auth.service import resolve_session
from app.staging_auth import build_staging_auth

BASE="http://localhost:8778"
CALLBACK=BASE+"/api/v1/auth/google/callback"
PROJECT="interviewcrest-519012"


@dataclass(frozen=True)
class ClientConfig:
    client_id:str
    secret:str=field(repr=False)


def load_client(path:Path):
    try:
        if path.suffix.lower()!=".json" or not path.is_file() or path.stat().st_size>65536:
            raise ValueError()
        config=json.loads(path.read_text(encoding="utf-8"))
        web=config["web"]
        if web.get("project_id")!=PROJECT:raise ValueError()
        if CALLBACK not in web["redirect_uris"]:raise ValueError()
        client=ClientConfig(web["client_id"],web["client_secret"])
        GoogleOIDC(client.client_id,client.secret,BASE)
        return client
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RuntimeError):
        raise ValueError("Use the InterviewCrest web client JSON with the exact localhost:8778 callback") from None


def _local_only():
    if (os.environ.get("IC_ENV","development") not in {"development","test"}
        or os.environ.get("RENDER","").strip().lower()=="true"):
        raise ValueError("Google trial is local-only; release HOLD")


class DisabledMailer:
    def send(self,*args):
        raise RuntimeError("Email sending is disabled in local OAuth trial")


def create_trial_app(factory,secret,provider,allowed,*,result_path=None):
    _local_only()
    app=build_staging_auth(factory,secret,BASE,DisabledMailer(),allowed,
        google_provider=provider,allow_local_oauth_trial=True,start_worker=False)

    @app.get("/",response_class=HTMLResponse)
    def index(request:Request):
        with factory() as db:
            authenticated=resolve_session(db,request.cookies.get("ic_session","")) is not None
        if authenticated and result_path:
            result_path.write_text(json.dumps({"status":"google_login_verified"},separators=(",",":")),encoding="utf-8")
        content=("""<h1>Google Sign-In successful</h1><p>Your Google account was verified in an isolated test. No email has been sent and no existing account was changed.</p>""" if authenticated else
            """<h1>InterviewCrest</h1><p>Google Sign-In test</p><a href="/api/v1/auth/google/start" style="display:block;background:#2563eb;color:#fff;padding:14px;text-align:center;border-radius:8px;text-decoration:none;font-weight:bold">Continue with Google</a><p>Local disposable account only. No email, production data or saved interview affected.</p>""")
        return HTMLResponse("<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>InterviewCrest Google trial</title><body style='font:16px/1.6 Arial;background:#f8fafc;color:#0f172a;margin:0;padding:24px'><main style='max-width:420px;margin:60px auto;padding:32px;background:white;border:1px solid #e2e8f0;border-radius:16px'>"+content+"</main></body></html>",
            headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})

    return app


def main():
    _local_only()
    import uvicorn
    parser=argparse.ArgumentParser()
    parser.add_argument("--client-file",required=True,type=Path)
    parser.add_argument("--allowed-email",required=True)
    args=parser.parse_args()
    cfg=load_client(args.client_file)
    result=Path(gettempdir())/"ic-google-local-trial-result.json"
    result.write_text(json.dumps({"status":"waiting_for_owner"}),encoding="utf-8")
    with TemporaryDirectory(prefix="ic-google-trial-") as temp:
        engine=build_engine(Settings("test",BASE,"","sqlite:///"+(Path(temp)/"trial.db").as_posix()))
        try:
            Base.metadata.create_all(engine)
            app=create_trial_app(build_session_factory(engine),secrets.token_bytes(32),
                GoogleOIDC(cfg.client_id,cfg.secret,BASE),[args.allowed_email],result_path=result)
            config=uvicorn.Config(app,host="127.0.0.1",port=8778,access_log=False,log_level="warning")
            server=uvicorn.Server(config)
            timer=threading.Timer(600,lambda:setattr(server,"should_exit",True))
            timer.daemon=True;timer.start()
            print("Local Google sign-in trial: http://localhost:8778/ (10 minute timeout)",flush=True)
            try:server.run()
            finally:timer.cancel()
        finally:engine.dispose()


if __name__=="__main__":main()
