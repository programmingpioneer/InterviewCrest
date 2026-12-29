"""Cloud access gate: optional code-based beta or verified account login."""
import hashlib
import hmac
import os
import re
import secrets
import time
from urllib.parse import parse_qs

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.core.shared_rate_limit import SharedRateLimiter

COOKIE="ic_beta_access"
ERROR="beta_access_required"

class BetaAccessRequired(Exception):
    pass

class BetaGate:
    error=ERROR
    def __init__(self,secret,code,days,environment,enforce_dev):
        if not isinstance(secret,bytes) or len(secret)<32 or not 1<=days<=30 or len(code.encode("utf-8"))>256:
            raise ValueError("Invalid beta access configuration")
        self._compare_key=hmac.digest(secret,b"interviewcrest:beta:compare:v1","sha256")
        self._digest=hmac.digest(self._compare_key,code.encode("utf-8"),"sha256")
        self._key=hmac.digest(secret,b"interviewcrest:beta:cookie:v1:"+self._digest,"sha256")
        self.days=days
        self.environment=environment
        self.enforce_dev=enforce_dev

    def check_code(self,code):
        # Compare fixed-length digests, never the raw input or its length.
        return hmac.compare_digest(hmac.digest(self._compare_key,code.encode("utf-8"),"sha256"),self._digest)

    def requires_agent(self,agent):
        return bool(getattr(agent,"cloud_plan_enabled",False) or (self.enforce_dev and agent is not None))

    def applies(self,app):
        return (self.environment!="development" or self.enforce_dev
                or bool(getattr(app.state.guest_agents,"cloud_plan_enabled",False))
                or getattr(app.state,"cloud_voice_provider",None) is not None)

    def _sign(self,purpose,expiry,nonce):
        value=f"{purpose}:{expiry}:{nonce}".encode("ascii")
        return hmac.new(self._key,value,hashlib.sha256).hexdigest()

    def issue(self,purpose="cookie",expiry=None):
        expiry=int(time.time())+self.days*86400 if expiry is None else expiry
        nonce=secrets.token_hex(16)
        return f"{expiry}.{nonce}.{self._sign(purpose,expiry,nonce)}"

    def expiry(self,value,purpose="cookie"):
        if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,12}\.[0-9a-f]{32}\.[0-9a-f]{64}",value):
            return None
        raw,nonce,signature=value.split(".")
        expiry=int(raw);now=int(time.time())
        valid=hmac.compare_digest(signature,self._sign(purpose,expiry,nonce))
        return expiry if valid and now<expiry<=now+self.days*86400 else None

    def allowed(self,request):
        return not self.applies(request.app) or bool(self.expiry(request.cookies.get(COOKIE,"")))

    def grant(self,request,identifier):
        expiry=self.expiry(request.cookies.get(COOKIE,""))
        return self.issue("session:"+identifier,expiry) if expiry else None

    def valid_grant(self,state,identifier):
        return bool(self.expiry(state.get("beta_cloud_grant"),"session:"+identifier))

class LoginGate(BetaGate):
    """A verified, unexpired account session is the cloud access credential."""
    error="sign_in_required"

    def __init__(self,secret,factory,environment,enforce_dev):
        if not isinstance(secret,bytes) or len(secret)<32:
            raise ValueError("Invalid cloud access configuration")
        self._key=hmac.digest(secret,b"interviewcrest:login-cloud:grant:v1","sha256")
        self.factory=factory
        self.days=1
        self.environment=environment
        self.enforce_dev=enforce_dev

    def _session(self,*,token=None,session_id=None):
        from sqlalchemy import select
        from app.db.models import AuthSession, User, utcnow
        from app.modules.auth.security import token_digest
        if token is not None:
            if not isinstance(token,str) or not token or len(token)>128:return None
            condition=AuthSession.token_digest==token_digest(token)
        elif type(session_id) is int and 0<session_id<=2**63-1:
            condition=AuthSession.id==session_id
        else:return None
        with self.factory() as db:
            return db.execute(select(AuthSession.id,AuthSession.user_id).join(User,User.id==AuthSession.user_id)
                .where(condition,AuthSession.revoked_at.is_(None),AuthSession.expires_at>utcnow(),
                       User.verified_at.is_not(None))).one_or_none()

    def allowed(self,request):
        return not self.applies(request.app) or self._session(token=request.cookies.get("ic_session","")) is not None

    def grant(self,request,identifier):
        session=self._session(token=request.cookies.get("ic_session",""))
        if session is None:return None
        session_id=session.id
        signed=self.issue("session:"+identifier+":login:"+str(session_id))
        # Only the signed grant and internal session ID are stored, never a login token.
        return f"{session_id}:{signed}"

    def valid_grant(self,state,identifier):
        value=state.get("beta_cloud_grant")
        if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,19}:[0-9]{1,12}\.[0-9a-f]{32}\.[0-9a-f]{64}",value):
            return False
        raw,signature=value.split(":",1)
        session_id=int(raw)
        if not self.expiry(signature,"session:"+identifier+":login:"+raw):return False
        session=self._session(session_id=session_id)
        return session is not None and state.get("ai_owner")=="user:"+str(session.user_id)


def gate_for(request):
    return getattr(request.app.state,"beta_gate",None)

def require_voice(request):
    gate=gate_for(request)
    if gate and not gate.allowed(request):raise BetaAccessRequired()

def agent_allowed(request,agent):
    gate=gate_for(request)
    return not gate or not gate.requires_agent(agent) or gate.allowed(request)

def session_allowed(gate,agents,state,identifier):
    return not gate or not gate.requires_agent(agents) or gate.valid_grant(state,identifier)

def page(status=200,failed=False):
    note='<p role="alert">Access could not be verified. Try again later.</p>' if failed else ""
    return HTMLResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>Private beta | InterviewCrest</title><style>body{font:16px system-ui;color:#0f172a;background:#f8fafc;margin:0;display:grid;min-height:100vh;place-items:center}main{background:white;padding:24px;border:1px solid #dbe3ee;border-radius:16px;width:min(360px,calc(100vw - 80px))}label,input,button{display:block;width:100%;box-sizing:border-box}input,button{padding:12px;border-radius:8px;border:1px solid #94a3b8;font:inherit;margin-top:8px}button{background:#2563eb;color:white;border:0;margin:16px 0}a{color:#1d4ed8}p{line-height:1.5} [role=alert]{color:#991b1b}</style></head><body><main><h1>Private beta access</h1><p>Enter the private code from InterviewCrest to unlock optional cloud AI when available. You can still browse, sign in or practise with reference questions without it. Unlocking access does not replace separate consent or enable unavailable providers.</p>"""+note+"""<form action="/beta-access" method="post"><label for="code">Access code</label><input type="password" id="code" name="code" required maxlength="256" autocomplete="off"><button type="submit">Unlock beta</button></form><a href="/guest/setup">Continue to Configure</a></main></body></html>""",status_code=status,headers={"Cache-Control":"no-store","X-Robots-Tag":"noindex,nofollow","Referrer-Policy":"same-origin"})

def register_beta(app):
    mode=os.getenv("IC_CLOUD_ACCESS_MODE","beta")
    code=os.getenv("IC_BETA_ACCESS_CODE","")
    app.state.beta_gate=None
    if mode not in ("beta","login"):
        raise ValueError("Invalid cloud access mode")
    if mode=="beta" and not code:return
    try:
        enforce=os.getenv("IC_BETA_ACCESS_ENFORCE_DEV","false")
        if enforce not in ("true","false"):raise ValueError()
        if mode=="login":
            gate=LoginGate(app.state.otp_secret,app.state.session_factory,os.getenv("IC_ENV",""),enforce=="true")
        else:
            days=int(os.getenv("IC_BETA_ACCESS_COOKIE_DAYS","14"))
            gate=BetaGate(app.state.otp_secret,code,days,os.getenv("IC_ENV",""),enforce=="true")
    except (ValueError,TypeError,UnicodeError):
        raise ValueError("Invalid cloud access configuration") from None
    app.state.beta_gate=gate

    @app.exception_handler(BetaAccessRequired)
    async def required(request,exc):
        return JSONResponse({"error":gate.error},status_code=401,headers={"Cache-Control":"no-store"})

    if mode=="login":return
    limiter=SharedRateLimiter(app.state.session_factory,app.state.otp_secret,"beta-access-v1")
    if hasattr(app.state,"staging_extra_limiters"):app.state.staging_extra_limiters.append(limiter)

    @app.get("/beta-access",include_in_schema=False)
    def show_beta():
        return page()

    @app.post("/beta-access",include_in_schema=False)
    async def enter_beta(request:Request):
        peer=request.client.host if request.client else "unknown"
        allowed=await run_in_threadpool(limiter.reserve_many,[("all",60,300,1),("peer:"+peer,5,300,1)])
        if not allowed:
            response=page(429,True);response.headers["Retry-After"]="300";return response
        try:
            if request.headers.get("content-type","").split(";",1)[0].lower()!="application/x-www-form-urlencoded":
                return page(401,True)
            raw=bytearray()
            async for chunk in request.stream():
                if len(raw)+len(chunk)>4096:return page(401,True)
                raw.extend(chunk)
            fields=parse_qs(raw.decode("utf-8"),keep_blank_values=True,strict_parsing=True,max_num_fields=1)
            values=fields.get("code",[])
            valid=gate.check_code(values[0] if len(values)==1 else "")
        except (ValueError,UnicodeError):
            valid=gate.check_code("")
        if not valid:return page(401,True)
        response=RedirectResponse("/guest/setup",status_code=303,headers={"Cache-Control":"no-store"})
        response.set_cookie(COOKIE,gate.issue(),max_age=gate.days*86400,httponly=True,secure=True,samesite="strict",path="/")
        return response
