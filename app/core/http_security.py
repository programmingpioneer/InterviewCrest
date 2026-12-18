"""HTTP safeguards for the V2 same-origin browser application."""
from urllib.parse import urlsplit
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

def origin_of(url):
    parsed=urlsplit(url)
    return (parsed.scheme,parsed.hostname,parsed.port or (443 if parsed.scheme=="https" else 80))

class BrowserSecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self,app,base_url):
        super().__init__(app)
        self.origin=origin_of(base_url)
    async def dispatch(self,request,call_next):
        if request.method not in {"GET","HEAD","OPTIONS"}:
            origin=request.headers.get("origin")
            try:
                valid=bool(origin and origin_of(origin)==self.origin and
                    urlsplit(origin).path in {"","/"} and not urlsplit(origin).query and
                    not urlsplit(origin).fragment and not urlsplit(origin).username)
            except ValueError:
                valid=False
            if not valid:
                return JSONResponse({"detail":"Invalid request origin"},status_code=403)
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="no-referrer"
        import re
        is_room = request.method == "GET" and re.fullmatch(r"/interview/room/[0-9]+", request.url.path) and response.status_code == 200
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=(self)" if is_room else "camera=(), geolocation=(), microphone=(self)"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
        return response
