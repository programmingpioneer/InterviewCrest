"""Stitch-derived, status-correct recovery pages; API callers keep JSON."""
from dataclasses import dataclass
from html import escape
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from app.public_exact import render_exact_public
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill


@dataclass(frozen=True)
class ErrorSpec:
    label:str
    heading:str
    description:str
    icon:str
    action:str="home"
    tone:str="info"


# These are actual HTTP responses, never demo routes or guessed browser errors.
SPECS={
400:ErrorSpec("Bad Request","We couldn't process that request","Check the address or submitted information, then try again. Your saved interviews can be found in your account.","triangle-alert"),
401:ErrorSpec("Sign-In Required","Sign in to continue","This page requires an authenticated account. Sign in and return to the page you need.","lock","login"),
403:ErrorSpec("Access Denied","You don't have access to this page","This destination is restricted. Ensure you are signed in to the correct account, or contact support.","shield-alert","login","danger"),
404:ErrorSpec("Page Not Found","We couldn't find that page","The link may be broken, moved, or tied to an expired guest session. Your saved runs and reports can be found in history. Pick a destination below to get back on track.","link","practice"),
405:ErrorSpec("Method Not Allowed","This action isn't available here","Open the page through the intended navigation or use the relevant form.","triangle-alert"),
408:ErrorSpec("Request Timeout","The request took too long","The connection may be slow. Retry the page when your connection is stable.","clock","retry"),
429:ErrorSpec("Too Many Requests","Let's take a short break","Too many requests arrived in a short time. Wait before trying again; repeated refreshes may delay access.","clock","wait"),
500:ErrorSpec("Unexpected Server Error","Something went wrong on our end","We hit a temporary issue while loading this view. Check your saved interview runs in history, try reloading or return home.","triangle-alert","retry","danger"),
501:ErrorSpec("Not Implemented","This action isn't supported","This feature is not available through the requested method. Choose a supported destination or ask for help.","wrench"),
502:ErrorSpec("Bad Gateway","An upstream service isn't responding","The server could not connect to a required service. Try again in a moment or return home.","globe","retry","danger"),
503:ErrorSpec("Service Unavailable","The service is temporarily unavailable","A temporary service issue may prevent this page from loading. Wait a moment before trying again.","wrench","retry","danger"),
504:ErrorSpec("Gateway Timeout","A service took too long to respond","A required service did not respond in time. Retry when the connection is available.","clock","retry","danger"),
505:ErrorSpec("HTTP Version Not Supported","This connection isn't supported","Try an updated browser or contact support for help with your connection.","globe"),
422:ErrorSpec("Invalid Request","Check the submitted information","Some request details could not be processed. Return to a supported page and try again.","triangle-alert"),
}

HEADERS={"Cache-Control":"no-store","X-Robots-Tag":"noindex, nofollow, noarchive",
         "X-Frame-Options":"DENY","X-Content-Type-Options":"nosniff",
         "Referrer-Policy":"no-referrer","Permissions-Policy":"camera=(), geolocation=(), microphone=()",
         "Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; media-src 'self' blob: data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"}


def icon(name):
    if name=="home":
        return '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="m3 10 9-7 9 7v10h-6v-7H9v7H3z" stroke-linejoin="round"/></svg>'
    return f'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><use href="/v2-static/ic-lucide-icons.svg?v=20261225-1#{name}"/></svg>'


def link(path,label,symbol,css):
    return f'<a class="{css}" href="{escape(path,quote=True)}">{icon(symbol)}<span>{escape(label)}</span></a>'


def panel_link(path,label,symbol):
    return f'<a href="{escape(path,quote=True)}" class="ic-error-destination">{icon(symbol)}<span>{escape(label)}</span>{icon("arrow-right")}</a>'


def render_error_page(code,extra_headers=None):
    spec=SPECS[code]
    home=link("/","Return to Homepage","home","ic-error-button primary")
    panel_status=""
    if spec.action=="retry":
        actions=f'<button type="button" class="ic-error-button primary" data-ic-retry-page>{icon("rotate-ccw")}<span>Retry Page</span></button>'+link("/","Return to Homepage","home","ic-error-button secondary")
    elif spec.action=="login":
        actions=link("/login","Sign In","user-round","ic-error-button primary")+link("/","Return to Homepage","home","ic-error-button secondary")
    elif spec.action=="practice":
        actions=home+link("/guest/setup","Start Free Practice","mic","ic-error-button secondary")
    else:
        actions=home+link("/help","Open Help","life-buoy","ic-error-button secondary")
    if code in (500,502,503,504):
        kicker="Recovery status"
        panel_title="Get back on track"
        panel_status=f'<div class="ic-error-status-info"><div><span>Saved Runs &amp; Reports</span><a href="/guest/history">Check history</a></div><div><span>Reference Code</span><strong>IC-ERR-{code}</strong></div></div>'
        links=panel_link("/help","Check Help & FAQ","life-buoy")+panel_link("/contact","Report Issue to Support","headset")
    else:
        kicker="Quick Recovery"
        panel_title="Popular destinations"
        links="".join(panel_link(*v) for v in (
            ("/articles","Preparation Articles & Guides","book-open"),
            ("/help","Help & FAQ Center","life-buoy"),
            ("/interview/devices","Device Setup & Permissions","video"),
            ("/contact","Contact Support","headset")))
        if code==429 and extra_headers and "Retry-After" in extra_headers:
            wait=str(extra_headers["Retry-After"])
            if wait.isdigit() and len(wait)<8:
                panel_status=f'<div class="ic-error-status-info"><div><span>Wait before retry</span><strong>{int(wait)} seconds</strong></div></div>'
    content=fill(template("stitch-error-content.html"),{
        "TONE":spec.tone,"STATUS_ICON":icon(spec.icon),"CODE":str(code),"LABEL":escape(spec.label),
        "HEADING":escape(spec.heading),"DESCRIPTION":escape(spec.description),"ACTIONS":actions,
        "KICKER":escape(kicker),"PANEL_TITLE":escape(panel_title),"PANEL_STATUS":panel_status,"LINKS":links,
    })
    response=render_exact_public("",spec.label,"error-state",content,
        '<link rel="stylesheet" href="/v2-static/stitch-error-states.css?v=1">',
        "",status=code,allowed=False,compact_footer=True)
    response.headers.update(HEADERS)
    if extra_headers:
        for key,value in extra_headers.items():
            if key.lower() in {"retry-after","www-authenticate","allow"}:response.headers[key]=value
    return response


def register_page_errors(app):
    def wants_page(request):
        return (request.method=="GET" and "text/html" in request.headers.get("accept","")
                and not request.url.path.startswith(("/api/","/v2-static/")))

    @app.exception_handler(HTTPException)
    async def http_error(request,exc):
        if exc.status_code in SPECS and wants_page(request):
            return render_error_page(exc.status_code,exc.headers)
        return await http_exception_handler(request,exc)

    @app.exception_handler(Exception)
    async def server_error(request,exc):
        if wants_page(request):
            return render_error_page(500)
        return JSONResponse({"detail":"Internal server error"},status_code=500,headers=HEADERS)
