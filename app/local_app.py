"""Explicit local-only application factory. Never deploy this test adapter."""
import secrets
from pathlib import Path
from fastapi import Request
from starlette.responses import JSONResponse
from app.main import create_app
from app.core.config import Settings
from app.core.http_security import BrowserSecurityMiddleware
from app.core.rate_limit import LocalRateLimiter
from app.db.session import build_engine, build_session_factory
from app.modules.auth.router import router as auth_router
from app.modules.admin.router import router as admin_router
from app.integrations.mail import TestMailer

def create_local_app(database_path: Path, base_url="http://127.0.0.1:8766", *, enable_adaptive_fixture=False):
    if not database_path.is_file():
        raise ValueError("Explicitly migrated local database required")
    engine=build_engine(Settings("development",base_url,"","sqlite:///"+database_path.resolve().as_posix()))
    app=create_app()
    app.state.session_factory=build_session_factory(engine)
    app.state.otp_secret=secrets.token_bytes(32)
    app.state.mailer=TestMailer()
    app.state.engine=engine
    app.state.adaptive_fixture_enabled=enable_adaptive_fixture is True
    limiter=LocalRateLimiter()
    app.state.interview_create_limiter=LocalRateLimiter()
    policies={"register":(5,900),"login":(5,300),"verify":(20,600),"forgot":(3,900),"reset":(5,900)}
    @app.middleware("http")
    async def limit_auth(request: Request,call_next):
        prefix="/api/v1/auth/"
        path=request.url.path
        if request.method=="POST" and path.startswith(prefix):
            operation=path[len(prefix):]
            if operation in policies:
                limit,window=policies[operation]
                peer=request.client.host if request.client else "unknown"
                if not limiter.allow((operation,peer),limit,window):
                    return JSONResponse({"detail":"Too many requests"},status_code=429,headers={"Retry-After":str(window),"Cache-Control":"no-store"})
        return await call_next(request)
    app.add_middleware(BrowserSecurityMiddleware,base_url=base_url)
    app.include_router(auth_router,prefix="/api/v1")
    from app.modules.auth.recovery_router import router as recovery_router
    app.include_router(recovery_router,prefix="/api/v1")
    app.include_router(admin_router,prefix="/api/v1")
    from app.modules.interviews.router import router as interview_router
    app.include_router(interview_router,prefix="/api/v1")
    from app.modules.evaluation.router import router as evaluation_router
    app.include_router(evaluation_router,prefix="/api/v1")
    from app.modules.interviews.adaptive_router import router as adaptive_router
    app.include_router(adaptive_router,prefix="/api/v1")
    from app.modules.learning.state_router import router as state_router
    app.state.learning_state_limiter=LocalRateLimiter()
    app.include_router(state_router,prefix="/api/v1")
    return app
