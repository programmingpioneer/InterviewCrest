"""Local admission and fixed-category operational events; no request data logged."""
import logging
import re
from threading import Lock
from time import monotonic

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from app.core.http_security import VOICE_TRANSCRIBE_PATH
from app.core.rate_limit import LocalRateLimiter

LOG=logging.getLogger(__name__)
_CATEGORIES={"auth","interview","voice","llm","report","health","static","other"}
_CODES={"http_error","quota_denied","quota_config_invalid","provider_cooldown","provider_unavailable","stream_interrupted"}
_STATUSES={401,403,413,429,500,501,502,503,504,505}
_GUEST_POLL=re.compile(r"/api/v1/guest-interviews/(?i:[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
_POLL_PATHS={"/api/v1/voice/capabilities","/api/v1/auth/navbar"}
_IMAGE_PATHS={"/api/v1/auth/workspace-image/avatar","/api/v1/auth/workspace-image/cover"}


class SafeEvents:
    """Fixed vocabulary, at most one warning per category/code/status per minute."""
    def __init__(self,clock=monotonic):
        self.clock=clock
        self.lock=Lock()
        self.windows={}

    def record(self,category,code,status=None):
        if (type(category) is not str or category not in _CATEGORIES
                or type(code) is not str or code not in _CODES
                or (status is not None and (type(status) is not int or status not in _STATUSES))):
            return False
        key=(category,code,status)
        now=self.clock()
        with self.lock:
            previous=self.windows.get(key)
            if previous and now<previous[0]+60:
                self.windows[key]=(previous[0],min(previous[1]+1,2_147_483_647))
                return False
            self.windows[key]=(now,0)
        LOG.warning("IC operation category=%s code=%s status=%s suppressed=%s",
                    category,code,status if status is not None else "-",previous[1] if previous else 0)
        return True


# Provider fallback may have an HTTP 200; record fixed reasons separately.
events=SafeEvents()


def category_for(path):
    if path.startswith("/api/v1/voice/") or (path.startswith("/api/v1/guest-interviews/") and "/voice/" in path):return "voice"
    if path.startswith(("/api/v1/auth/","/login","/register","/verify-email","/settings")):return "auth"
    if path.startswith(("/guest/report/","/guest/score/","/guest/history","/my-progress")):return "report"
    if path.startswith(("/api/v1/guest-interviews","/api/v1/interviews","/guest/studio/","/guest/setup")):return "interview"
    if path in ("/readyz","/api/v1/health"):return "health"
    if path.startswith("/v2-static/"):return "static"
    return "other"


class OperationalSafetyMiddleware:
    """Coarse per-process admission before buffering and database-backed guards.

    Durable mutation/AI quotas remain authoritative. Poll admission is an
    additional cheap circuit and never trusts arbitrary forwarded IP headers.
    """
    def __init__(self,app,large_uploads=4,poll_limit=300,global_poll_limit=1200):
        self.app=app
        self.capacity=large_uploads
        self.active=0
        self.lock=Lock()
        self.poll_limit=poll_limit
        self.global_poll_limit=global_poll_limit
        self.polls=LocalRateLimiter(max_keys=4096)
        self.monitor=SafeEvents()

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":return await self.app(scope,receive,send)
        path=scope.get("path","")
        method=scope.get("method")
        category=category_for(path)
        admitted=False
        started=False

        async def observe(message):
            nonlocal started
            if message["type"]=="http.response.start":
                started=True
                status=message["status"]
                if status in _STATUSES:self.monitor.record(category,"http_error",status)
            await send(message)

        async def deny(seconds):
            await JSONResponse({"detail":"Too many requests. Please retry shortly."},status_code=429,
                headers={"Retry-After":str(seconds),"Cache-Control":"no-store"})(scope,receive,observe)

        try:
            if method=="GET" and (path in _POLL_PATHS or _GUEST_POLL.fullmatch(path)):
                client=scope.get("client")
                peer=client[0] if client else "unknown"
                if not self.polls.allow(("peer",peer),self.poll_limit,60) or not self.polls.allow("global",self.global_poll_limit,60):
                    return await deny(60)
            if method=="POST" and (path in _IMAGE_PATHS or VOICE_TRANSCRIBE_PATH.fullmatch(path)):
                with self.lock:
                    if self.active<self.capacity:
                        self.active+=1
                        admitted=True
                if not admitted:return await deny(3)
            return await self.app(scope,receive,observe)
        except Exception:
            # Starlette's default 500 handler re-raises the original error to
            # the ASGI server, whose traceback may contain private DB/provider
            # diagnostics. Stop it here before it crosses that boundary.
            if started:
                self.monitor.record(category,"stream_interrupted",500)
                raise RuntimeError("InterviewCrest response interrupted") from None
            headers=Headers(scope=scope)
            response=None
            if method=="GET" and "text/html" in headers.get("accept","") and not path.startswith(("/api/","/v2-static/")):
                try:
                    from app.page_errors import render_error_page
                    response=render_error_page(500)
                except Exception:
                    pass
            if response is None:
                response=JSONResponse({"detail":"Internal server error"},status_code=500,headers={"Cache-Control":"no-store"})
            return await response(scope,receive,observe)
        finally:
            if admitted:
                with self.lock:self.active-=1
