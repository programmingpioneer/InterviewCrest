"""Isolated staging auth integration slice; no public deployment entry point.

Explicit injected factory and mailer. The production release gate remains unchanged.
No startup migration, real network transport, or real mail is configured here.
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from fastapi import FastAPI,Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from email_validator import validate_email
from app.core.http_security import BrowserSecurityMiddleware,SmallJsonBodyMiddleware
from app.core.shared_rate_limit import SharedRateLimiter
from app.integrations.staging_mail import MailDeliveryError
from app.modules.auth.router import router as auth_router
from app.modules.auth.recovery_router import router as recovery_router
from app.modules.auth.deletion_router import router as deletion_router
from app.modules.auth.mail_worker import drain_one,reap_welcome
from app.modules.auth.mail_outbox import reap_mail_jobs

LOG=logging.getLogger(__name__)


class BudgetedMailer:
    def __init__(self,mailer,limiter):
        self._mailer=mailer
        self._limiter=limiter

    def send(self,purpose,recipient,value,job_id):
        # Staging budget, per UTC day, includes retries; shared account has
        # other apps. Exhaustion is terminal for this job, not a send.
        if not self._limiter.allow("all-delivery-attempts",30,86400):
            raise MailDeliveryError("Staging mail budget unavailable",retryable=False)
        return self._mailer.send(purpose,recipient,value,job_id)


def build_staging_auth(factory,secret,base_url,mailer,allowed_recipients,*,start_worker=False,google_provider=None,allow_local_oauth_trial=False,include_auth_pages=False,allow_local_staging_workspace=False,open_registration=False):
    """Build a dependency-injected auth slice for isolated staging tests.

    start_worker is explicit. Do not expose this partial app as the product.
    The deployment factory must verify schema, credential ownership and tracking.
    """
    parsed=urlsplit(base_url)
    import os
    local_trial=(allow_local_oauth_trial is True and base_url=="http://localhost:8778"
        and os.environ.get("IC_ENV","development") in {"development","test"}
        and os.environ.get("RENDER","").strip().lower()!="true" and not start_worker)
    from app.core.staging import local_staging_workspace_allowed
    local_workspace=allow_local_staging_workspace is True and local_staging_workspace_allowed(base_url)
    if allow_local_staging_workspace and not local_workspace:
        raise ValueError("Local staging workspace requires the exact loopback origin")
    if ((parsed.scheme!="https" and not local_trial and not local_workspace) or not parsed.hostname or parsed.username is not None
        or parsed.password is not None or parsed.path not in ("","/") or parsed.query or parsed.fragment):
        raise ValueError("HTTPS origin required")
    if not isinstance(secret,bytes) or len(secret)<32:
        raise ValueError("Persistent secret required")
    allowed=frozenset(validate_email(v,check_deliverability=False).normalized.casefold() for v in allowed_recipients)
    if type(open_registration) is not bool or (open_registration and allowed) or (not open_registration and not allowed):
        raise ValueError("Choose one explicit staging registration policy")
    global_limit=SharedRateLimiter(factory,secret,"staging-auth-global")
    peer_limit=SharedRateLimiter(factory,secret,"staging-auth-peer")
    quota=SharedRateLimiter(factory,secret,"staging-mail")
    budgeted=BudgetedMailer(mailer,quota)
    def tick():return drain_one(factory,secret,budgeted)

    @asynccontextmanager
    async def lifespan(app):
        stop=asyncio.Event()
        async def run():
            cycles=0
            while not stop.is_set():
                try:
                    worked=await asyncio.to_thread(tick)
                    if cycles%30==0:
                        await asyncio.to_thread(reap_mail_jobs,factory)
                        await asyncio.to_thread(reap_welcome,factory)
                        limiters=[global_limit,peer_limit,quota,app.state.auth_identity_limiter]
                        if google_provider is not None:limiters.append(app.state.google_rate_limiter)
                        limiters.extend(getattr(app.state,"staging_extra_limiters",[]))
                        for limiter in limiters:await asyncio.to_thread(limiter.cleanup_expired)
                    cycles+=1
                    delay=0.05 if worked else 2
                except Exception:
                    # Do not log raw exceptions or account values.
                    LOG.warning("Staging email worker temporarily unavailable")
                    delay=5
                try:
                    await asyncio.wait_for(stop.wait(),timeout=delay)
                except asyncio.TimeoutError:pass
        async def run_media():
            # Independent from email; either provider can fail without starving the other.
            while not stop.is_set():
                try:
                    await asyncio.to_thread(app.state.media_cleanup_tick)
                except Exception:
                    LOG.warning("Staging media cleanup temporarily unavailable")
                try:
                    await asyncio.wait_for(stop.wait(),timeout=60)
                except asyncio.TimeoutError:pass
        task=asyncio.create_task(run()) if start_worker else None
        media_task=asyncio.create_task(run_media()) if start_worker and callable(getattr(app.state,"media_cleanup_tick",None)) else None
        try:yield
        finally:
            stop.set()
            if task is not None:await task
            if media_task is not None:await media_task

    app=FastAPI(title="InterviewCrest staging auth slice",docs_url=None,
        redoc_url=None,openapi_url=None,lifespan=lifespan)
    app.state.session_factory=factory
    app.state.otp_secret=secret
    app.state.mailer=mailer
    app.state.auth_identity_limiter=SharedRateLimiter(factory,secret,"staging-auth-identity")
    app.state.durable_auth_mail=True
    app.state.staging_recipients=allowed
    app.state.staging_open_registration=open_registration
    app.state.mail_tick=tick
    app.state.disposable_guest_preview=False

    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({"detail":"Invalid request data"},status_code=422,
            headers={"Cache-Control":"no-store"})

    @app.middleware("http")
    async def limit_auth(request:Request,call_next):
        product_guard=getattr(app.state,"staging_product_write_guard",None)
        if product_guard is not None:
            denied=await asyncio.to_thread(product_guard,request)
            if denied is not None:return denied
        if request.method=="POST" and request.url.path.startswith("/api/v1/auth/"):
            operation=request.url.path.removeprefix("/api/v1/auth/")
            policies={"register":(5,900),"resend-verification":(5,900),"verification-delivery":(20,300),"verify":(20,600),"login":(5,300),
                "forgot":(3,900),"reset":(5,900),"deletion/request-code":(3,600),
                "deletion/confirm":(10,600),"logout":(20,300)}
            limit,window=policies.get(operation,(5,300))
            peer=request.client.host if request.client else "unknown"
            if not global_limit.allow("all-auth-posts",240,3600) or not peer_limit.allow((operation,peer),limit,window):
                return JSONResponse({"detail":"Too many requests"},status_code=429,
                    headers={"Cache-Control":"no-store","Retry-After":str(window)})
        return await call_next(request)

    app.add_middleware(SmallJsonBodyMiddleware)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=[parsed.hostname])
    from app.core.operational_safety import OperationalSafetyMiddleware
    app.add_middleware(OperationalSafetyMiddleware)
    app.add_middleware(BrowserSecurityMiddleware,base_url=base_url)
    app.include_router(auth_router,prefix="/api/v1")
    app.include_router(recovery_router,prefix="/api/v1")
    app.include_router(deletion_router)
    if google_provider is not None:
        from app.modules.auth.google_router import router as google_router
        app.state.google_provider=google_provider
        app.state.google_rate_limiter=SharedRateLimiter(factory,secret,"staging-google")
        app.include_router(google_router)
    if include_auth_pages:
        from pathlib import Path
        from app.auth_pages import register_auth_pages
        from app.candidate_static import CandidateStaticFiles
        app.mount("/v2-static",CandidateStaticFiles(directory=Path(__file__).resolve().parent/"static"),name="staging-auth-static")
        register_auth_pages(app)
    return app
