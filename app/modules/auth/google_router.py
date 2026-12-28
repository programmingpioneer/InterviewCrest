"""Explicit staging-only Google authorization code flow.

Callback consumes persisted state before token exchange. No automatic linking
by email. Existing locally password-authenticated accounts require a separate
authenticated linking flow; never silently merge them with a Google account.
"""
from datetime import timedelta
import base64,hashlib,hmac,secrets,re
from fastapi import APIRouter,Request,HTTPException,Depends
from fastapi.responses import RedirectResponse,HTMLResponse
from starlette.background import BackgroundTask
from html import escape
from sqlalchemy import select,delete
from sqlalchemy.exc import IntegrityError
from app.db.models import GoogleLoginAttempt,GoogleIdentityLink,User,WorkspaceMediaObject,utcnow
from app.modules.auth.router import db_session,staging_recipient_allowed
from app.modules.auth.security import hash_password
from app.modules.auth.service import issue_session,revoke_session
from app.modules.auth.mail_worker import queue_welcome
from app.integrations.google_oidc import GoogleOAuthError

router=APIRouter(prefix="/api/v1/auth/google")
COOKIE="ic_google_state"
RETURN_COOKIE="ic_google_return"
PATH="/api/v1/auth/google"


def _derived(secret,state,kind):
    return base64.urlsafe_b64encode(hmac.new(secret,("google:"+kind+":"+state).encode(),hashlib.sha256).digest()).decode().rstrip("=")


def _rate(request,operation,limit):
    lim=request.app.state.google_rate_limiter
    peer=request.client.host if request.client else "unknown"
    if not lim.allow(("global",operation),120,3600) or not lim.allow((operation,peer),limit,600):
        raise HTTPException(429,"Too many requests")


@router.get("/start")
def start(request:Request,db=Depends(db_session)):
    _rate(request,"start",12)
    secret=request.app.state.otp_secret
    state=secrets.token_urlsafe(32)
    now=utcnow()
    expired=list(db.scalars(select(GoogleLoginAttempt.state_digest).where(GoogleLoginAttempt.expires_at<=now).limit(100)))
    if expired:db.execute(delete(GoogleLoginAttempt).where(GoogleLoginAttempt.state_digest.in_(expired),GoogleLoginAttempt.expires_at<=now))
    db.add(GoogleLoginAttempt(state_digest=hashlib.sha256(state.encode()).hexdigest(),expires_at=now+timedelta(minutes=10)))
    db.commit()
    url=request.app.state.google_provider.authorization_url(state,_derived(secret,state,"nonce"),_derived(secret,state,"pkce"))
    response=RedirectResponse(url,status_code=303,headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})
    response.set_cookie(COOKIE,state,httponly=True,secure=True,samesite="lax",max_age=600,path=PATH)
    report=request.query_params.getlist("guest_report")
    report_id=report[0] if len(report)==1 else ""
    if re.fullmatch(r"[0-9a-f]{32}",report_id):
        from app.modules.interviews import guest
        try:
            item=guest.owned(db,request,report_id)
            if guest.state_of(item).get("finished"):
                value=report_id+"."+_derived(secret,state,"return:"+report_id)
                response.set_cookie(RETURN_COOKIE,value,httponly=True,secure=True,samesite="lax",max_age=600,path=PATH)
                return response
        except HTTPException:
            pass
    response.delete_cookie(RETURN_COOKIE,path=PATH,secure=True,httponly=True,samesite="lax")
    return response


def _import_google_avatar(app,user_id,picture):
    # Best effort after account commit and response. No third-party image URL
    # goes into the DB, HTML, browser or public profile.
    media=getattr(app.state,"workspace_media",None)
    limiter=getattr(app.state,"workspace_media_limiter",None)
    fetch=getattr(app.state.google_provider,"fetch_avatar",None)
    if media is None or limiter is None or not callable(fetch):return
    try:
        if not limiter.allow("all-upload-attempts",20,86400):return
        data=fetch(picture)
        if data:media.upload(user_id,"avatar",data,only_if_absent=True)
    except Exception:
        # A transient photo failure must never prevent access to the new account.
        return


@router.get("/callback")
def callback(request:Request,db=Depends(db_session)):
    _rate(request,"callback",30)
    states=request.query_params.getlist("state");codes=request.query_params.getlist("code")
    state=states[0] if len(states)==1 else ""
    cookie=request.cookies.get(COOKIE,"")
    if (not re.fullmatch(r"[A-Za-z0-9_-]{43}",state) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",cookie) or not hmac.compare_digest(cookie,state)
        or len(codes)!=1 or not 1<=len(codes[0])<=2048 or request.query_params.get("error")):
        raise HTTPException(400,"Google sign-in could not be verified")
    if db.execute(delete(GoogleLoginAttempt).where(
        GoogleLoginAttempt.state_digest==hashlib.sha256(state.encode()).hexdigest(),
        GoogleLoginAttempt.expires_at>utcnow())).rowcount!=1:
        db.rollback();raise HTTPException(400,"Google sign-in expired or already used")
    # Commit before provider I/O; release DB connection.
    db.commit()
    secret=request.app.state.otp_secret
    try:
        identity=request.app.state.google_provider.exchange(codes[0],_derived(secret,state,"pkce"),_derived(secret,state,"nonce"))
    except (GoogleOAuthError,ValueError):
        raise HTTPException(400,"Google sign-in could not be verified") from None
    if not staging_recipient_allowed(request,identity.email):
        raise HTTPException(403,"This account is not approved for staging")
    avatar_user_id=None
    try:
        link=db.get(GoogleIdentityLink,identity.subject)
        if link:
            user=db.get(User,link.user_id)
            if not user or user.role!="candidate" or user.verified_at is None or user.email!=identity.email:
                raise HTTPException(409,"Google account must be reviewed")
        else:
            if db.scalar(select(User.id).where(User.email==identity.email)) is not None:
                raise HTTPException(409,"Sign in to your existing InterviewCrest account first")
            user=User(name=identity.name,email=identity.email,role="candidate",
                password_hash=hash_password(secrets.token_urlsafe(32)),verified_at=utcnow())
            db.add(user);db.flush()
            db.add(GoogleIdentityLink(subject=identity.subject,user_id=user.id,created_at=utcnow()))
            db.flush()
            queue_welcome(db,user.id)
        token=issue_session(db,user,expected_password_hash=user.password_hash)
        # issue_session holds the verified user write lock before this lookup.
        # Older Google accounts without a workspace can now initialize once.
        from app.modules.auth.signup_identity import initialize_handle
        _,created=initialize_handle(db,user)
        if created and not db.scalar(select(WorkspaceMediaObject.key).where(
            WorkspaceMediaObject.user_id==user.id,WorkspaceMediaObject.kind=="avatar").limit(1).with_for_update()):
            avatar_user_id=user.id
        revoke_session(db,request.cookies.get("ic_session",""))
        db.commit()
    except (IntegrityError,ValueError):
        db.rollback();raise HTTPException(409,"Sign-in changed; please try again") from None
    destination="/"
    intent=request.cookies.get(RETURN_COOKIE,"")
    report_id,sep,signature=intent.partition(".")
    if sep and re.fullmatch(r"[0-9a-f]{32}",report_id) and re.fullmatch(r"[A-Za-z0-9_-]{43}",signature) and hmac.compare_digest(signature,_derived(secret,state,"return:"+report_id)):
        destination=f"/guest/score/{report_id}?open=1"
    # A top-level document makes the next navigation same-origin. This keeps
    # SameSite=Strict and avoids the cross-site redirect-chain cookie omission.
    target=escape(destination,quote=True)
    # Inline critical styling avoids a second stylesheet fetch or an unstyled
    # white flash. The navigation remains immediate; no artificial waiting.
    page=('<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="robots" content="noindex,nofollow">'
        '<title>Signed in | InterviewCrest</title>'
        '<style>html{background:#eef3fb;color:#181c1f;font-family:Inter,system-ui,sans-serif}'
        'body{margin:0;min-height:100vh;min-height:100dvh;display:grid;place-items:center;'
        'padding:16px;box-sizing:border-box;background:radial-gradient(ellipse at 20% 5%,#dce7ff,transparent 65%),#eef3fb}'
        '.ic-auth-transition{width:min(100%,390px);box-sizing:border-box;padding:28px 22px;'
        'border:1px solid #d8dfec;border-radius:20px;background:#fff;text-align:center;box-shadow:0 12px 38px #1e40af0d}'
        '.ic-auth-logo{width:170px;max-width:100%;height:auto;display:block;margin:0 auto 23px}'
        '.ic-auth-check{display:grid;place-items:center;width:54px;height:54px;margin:0 auto 14px;'
        'background:#e3f4f1;color:#006a61;border-radius:50%}'
        'h1{font-size:clamp(20px,5vw,24px);line-height:1.3;margin:0 0 8px;letter-spacing:-.02em}'
        'p{font-size:14px;line-height:1.6;color:#475569;margin:0}'
        '.ic-auth-progress{height:4px;width:100%;background:#e8eeff;overflow:hidden;border-radius:99px;margin:22px 0}'
        '.ic-auth-progress span{display:block;width:34%;height:100%;border-radius:99px;background:#1e40af;animation:transfer 1.3s ease-in-out infinite alternate}'
        '@keyframes transfer{from{transform:translateX(0)}to{transform:translateX(195%)}}'
        '.ic-auth-continue{display:inline-flex;align-items:center;justify-content:center;min-height:44px;'
        'border:1px solid #d8dfec;border-radius:99px;padding:0 18px;text-decoration:none;color:#1e40af;font-weight:650;font-size:13px}'
        '.ic-auth-continue:focus-visible{outline:3px solid #2563eb;outline-offset:3px}'
        '@media(max-height:420px){body{place-items:start center}.ic-auth-transition{padding:18px}.ic-auth-logo{margin-bottom:12px}}'
        '@media(prefers-reduced-motion:reduce){.ic-auth-progress span{animation:none;transform:none;width:100%}}</style>'
        '<script src="/v2-static/auth-google-success.js?v=20261228-2"></script>'
        '<meta http-equiv="refresh" content="0;url='+target+'">'
        '</head><body><main class="ic-auth-transition">'
        '<img class="ic-auth-logo" src="/v2-static/interviewcrest-owner-logo-hd.svg?v=1" width="170" height="50" alt="InterviewCrest">'
        '<div class="ic-auth-check" aria-hidden="true"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 4 4L19 6"/></svg></div>'
        '<div role="status" aria-live="polite"><h1>Signed in successfully</h1><p>Your account is ready. Taking you back to InterviewCrest.</p></div>'
        '<div class="ic-auth-progress" aria-hidden="true"><span></span></div>'
        '<a class="ic-auth-continue" href="'+target+'">Continue to InterviewCrest</a></main></body></html>')
    photo=getattr(identity,"picture",None)
    background=BackgroundTask(_import_google_avatar,request.app,avatar_user_id,photo) if avatar_user_id is not None and photo else None
    response=HTMLResponse(page,headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"},background=background)
    response.delete_cookie(RETURN_COOKIE,path=PATH,secure=True,httponly=True,samesite="lax")
    response.delete_cookie(COOKIE,path=PATH,secure=True,httponly=True,samesite="lax")
    response.set_cookie("ic_session",token,httponly=True,secure=True,samesite="strict",max_age=43200)
    return response
