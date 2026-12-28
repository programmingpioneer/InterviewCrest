"""HTTP safeguards for the V2 same-origin browser application."""
import logging
import os
import re
from urllib.parse import urlsplit

VOICE_AUDIO_MAX = 4 * 1024 * 1024
VOICE_MULTIPART_OVERHEAD_MAX = 64 * 1024
# Reject case-variant paths separately: only the UUID is case-insensitive.
VOICE_TRANSCRIBE_PATH = re.compile(r"/api/v1/guest-interviews/(?i:[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/voice/transcribe")

def log_voice_body_limit(lengths):
    declared = int(lengths[0]) if len(lengths)==1 and lengths[0].isdigit() and len(lengths[0])<=12 else None
    logging.getLogger(__name__).warning("POST /api/v1/guest-interviews/{identifier}/voice/transcribe content_length=%s code=voice_body_limit", declared)

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.seo import indexable, private_path

def origin_of(url):
    parsed=urlsplit(url)
    port=parsed.port
    return (parsed.scheme,parsed.hostname,port if port is not None else (443 if parsed.scheme=="https" else 80))

class BrowserSecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self,app,base_url):
        super().__init__(app)
        self.origin=origin_of(base_url)
        max_age=os.getenv("IC_HSTS_MAX_AGE_SECONDS","300")
        if not re.fullmatch(r"[0-9]{1,8}",max_age) or int(max_age)>31536000:
            raise ValueError("IC_HSTS_MAX_AGE_SECONDS must be an integer from 0 to 31536000")
        # Staging uses a short host-only HSTS policy. Never preload or include subdomains.
        self.hsts_value=f"max-age={int(max_age)}"
    async def dispatch(self,request,call_next):
        # Trust only ASGI scheme as established by the server's trusted proxy handling;
        # never inspect a client-supplied X-Forwarded-Proto header here.
        hsts = {"Strict-Transport-Security": self.hsts_value} if request.scope.get("scheme")=="https" else {}
        if request.method not in {"GET","HEAD","OPTIONS"}:
            # Refuse ambiguous duplicate Origin fields rather than trusting only the first.
            origins=request.headers.getlist("origin")
            origin=origins[0] if len(origins)==1 else None
            try:
                valid=bool(origin and origin_of(origin)==self.origin and
                    urlsplit(origin).path in {"","/"} and not urlsplit(origin).query and
                    not urlsplit(origin).fragment and urlsplit(origin).username is None and
                    urlsplit(origin).password is None)
            except ValueError:
                valid=False
            if not valid:
                return JSONResponse({"detail":"Invalid request origin"},status_code=403,headers={
                    "Cache-Control":"no-store","X-Robots-Tag":"noindex,nofollow",
                    "X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY",
                    "Referrer-Policy":"no-referrer","Permissions-Policy":"camera=(), geolocation=(), microphone=()",
                    **hsts})
        response=await call_next(request)
        response.headers.update(hsts)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        # Native same-origin beta form needs its Origin preserved. No cross-origin referrer
        # is sent by "same-origin"; all other routes retain the existing no-referrer policy.
        beta_form = (request.url.path=="/beta-access" and getattr(request.app.state,"beta_gate",None)
                     and "text/html" in response.headers.get("content-type",""))
        response.headers["Referrer-Policy"]="same-origin" if beta_form else "no-referrer"
        import re
        allows_camera = request.method == "GET" and re.fullmatch(
            r"/(?:interview/(?:setup|room/[0-9]+)|(?:topic|role)-interview(?:/room/[0-9]+)?|guest/(?:setup|studio/[0-9a-f]{32}))",
            request.url.path) and response.status_code == 200
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=(self)" if allows_camera else "camera=(), geolocation=(), microphone=()"
        path=request.url.path
        html="text/html" in response.headers.get("content-type","")
        public=indexable(path) and response.status_code==200
        if html or private_path(path):
            if not public:
                response.headers["X-Robots-Tag"]="noindex, nofollow, noarchive"
                response.headers["Cache-Control"]="no-store"
            if html and not path.startswith("/preview"):
                response.headers["Content-Security-Policy"]=("default-src 'self'; script-src 'self'; "
                    "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; "
                    "connect-src 'self'; media-src 'self' blob: data:; object-src 'none'; "
                    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
        return response

class SmallJsonBodyMiddleware:
    """Bound actual received bytes before schema parsing on small JSON endpoints."""
    def __init__(self,app,limit=32768):
        self.app,self.limit=app,limit

    async def __call__(self,scope,receive,send):
        path=scope.get("path","")
        voice_path = bool(VOICE_TRANSCRIBE_PATH.fullmatch(path))
        if (scope["type"]!="http" or (scope.get("method") in {"GET","HEAD","OPTIONS"} and not voice_path) or not (
            path=="/api/v1" or path.startswith("/api/v1/")
        )):
            return await self.app(scope,receive,send)
        # Existing exact image upload exceptions remain unchanged. Other APIs stay at 32 KiB.
        limit = 4*1024*1024 if scope.get('method') == 'POST' and path in {'/api/v1/auth/workspace-image/avatar','/api/v1/auth/workspace-image/cover'} else self.limit
        # Only exact POST /api/v1/guest-interviews/{identifier}/voice/transcribe,
        # multipart/form-data: 4 MiB audio + 64 KiB framing, enforced incrementally.
        voice_post = voice_path and scope.get("method") == "POST"
        content_types = [v for k,v in scope.get("headers",[]) if k.lower()==b"content-type"]
        multipart = len(content_types)==1 and content_types[0].split(b";",1)[0].strip().lower()==b"multipart/form-data"
        if voice_post and multipart:
            limit = VOICE_AUDIO_MAX + VOICE_MULTIPART_OVERHEAD_MAX
        # Enforce both declared and actually received bytes, including chunks.
        lengths=[value for name,value in scope.get("headers",[]) if name.lower()==b"content-length"]
        if lengths:
            if len(lengths)!=1 or not lengths[0].isdigit() or len(lengths[0])>12:
                return await JSONResponse({"detail":"Invalid content length"},status_code=400,
                    headers={"Cache-Control":"no-store"})(scope,receive,send)
            if int(lengths[0])>limit:
                if voice_post:log_voice_body_limit(lengths)
                return await JSONResponse({"detail":"Request body is too large"},status_code=413,
                    headers={"Cache-Control":"no-store"})(scope,receive,send)
        buffer=bytearray()
        size=0
        while True:
            event=await receive()
            if event["type"]=="http.disconnect":
                return
            if event["type"]!="http.request":
                continue
            body=event.get("body",b"")
            size+=len(body)
            if size>limit:
                if voice_post:log_voice_body_limit(lengths)
                response=JSONResponse({"detail":"Request body is too large"},status_code=413,
                                      headers={"Cache-Control":"no-store"})
                return await response(scope,receive,send)
            if body:buffer.extend(body)
            if not event.get("more_body",False):
                break
        if voice_post and not multipart:
            return await JSONResponse({"detail":"Send multipart/form-data audio."},status_code=415,
                headers={"Cache-Control":"no-store"})(scope,receive,send)
        sent=False
        async def replay():
            nonlocal sent
            if not sent:
                sent=True
                return {"type":"http.request","body":bytes(buffer),"more_body":False}
            return await receive()
        return await self.app(scope,replay,send)
