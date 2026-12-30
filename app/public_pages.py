"""Public product pages. Fixed route allowlist; no provider calls or user data."""
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, RedirectResponse
from app.seo import metadata, robots_text, sitemap_xml, DESCRIPTIONS

ROOT=Path(__file__).resolve().parent/"templates"
router=APIRouter()
PAGES={
"/":("Interview preparation, built around you","stitch-home-content.html"),
"/features":("Features","stitch-capabilities-content.html"),
"/feedback":("Feedback & Scoring","stitch-feedback-content.html"),
"/role-tracks":("Role Tracks","stitch-role-tracks-content.html"),
"/how-it-works":("How it works","public-how.html"),

"/help":("Help Center & FAQ","stitch-help-content.html"),
"/privacy":("Privacy information","stitch-legal-content.html"),
"/terms":("Practice terms","stitch-legal-content.html"),
"/contact":("Contact options","stitch-legal-content.html"),
"/cookies":("Cookie policy","stitch-legal-content.html"),
"/interview/permissions":("Microphone and camera access","device-guidance.html"),
"/interview/devices":("Camera and microphone setup","device-guidance.html"),
"/about":("About InterviewCrest","public-about.html"),
}

def public_page(path, request=None):
    if path == "/":
        from app.modules.interviews.guest_routes import landing_page
        return landing_page()
    if path == "/help":
        from app.public_exact import render_exact_public
        from app.public_legal import support_email_link
        content=(ROOT/"stitch-help-content.html").read_text(encoding="utf-8").replace(
            "{{SUPPORT_EMAIL_LINK}}",
            support_email_link("Email support","inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-full bg-surface-white text-ink font-body text-label-sm hover:bg-surface-alt transition-colors"))
        return render_exact_public(path,"Help Center & FAQ","help-center",content,
            '<link rel="stylesheet" href="/v2-static/stitch-help-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-help.css?v=20261229-content">',
            '<script src="/v2-static/help-search.js?v=20261227-stitch2" defer></script>')
    if path == "/feedback":
        from app.public_feedback import feedback_page
        return feedback_page()
    if path == "/role-tracks":
        from app.public_role_tracks import role_tracks_page
        return role_tracks_page(request)
    if path == "/features":
        from app.public_capabilities import capabilities_page
        return capabilities_page()
    if path in {"/privacy","/terms","/cookies","/contact"}:
        from app.public_legal import legal_page
        return legal_page(path)
    title,filename=PAGES[path]
    return render_public(path,title,filename)

def render_public(path,title,filename,status=200):
    content=(ROOT/filename).read_text(encoding="utf-8")
    if path == "/about":
        from app.public_legal import support_email_link
        content=content.replace("{{SUPPORT_EMAIL_LINK}}",support_email_link("Email support","text-cobalt underline"))
    from app.public_exact import render_exact_public
    styles='<link rel="stylesheet" href="/v2-static/stitch-public-info-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-public-info.css?v=20261229-workflow">'
    if path in {"/interview/permissions","/interview/devices"}:
        styles+='<link rel="stylesheet" href="/v2-static/ic-device-guide.css?v=20261229-1">'
    scripts='<script src="/v2-static/help-search.js?v=smooth-20261225-2" defer></script>' if path=="/help" else ""
    return render_exact_public(path,title,"public-info",'<div id="public-info">'+content+'</div>',styles,scripts,status=status,allowed=path in DESCRIPTIONS)


def register(path):
    def render(request: Request):
        from app.navbar_initial import initial_guest_nav
        return initial_guest_nav(public_page(path,request),request)
    router.add_api_route(path,render,methods=["GET"],include_in_schema=False,name="public_"+path.strip("/").replace("-","_"))
for path in PAGES:
    if path!="/":register(path)

@router.get("/live-interview",include_in_schema=False)
def retired_live_intro():
    return RedirectResponse("/guest/setup",status_code=308,headers={"Cache-Control":"no-store"})

@router.get("/robots.txt",include_in_schema=False)
def robots():
    return PlainTextResponse(robots_text(),headers={"Cache-Control":"no-store"})

@router.get("/sitemap.xml",include_in_schema=False)
def sitemap():
    xml=sitemap_xml()
    if xml is None:
        return PlainTextResponse("Configure the verified HTTPS public site origin before publishing the sitemap.",status_code=503,headers={"X-Robots-Tag":"noindex","Cache-Control":"no-store"})
    return Response(xml,media_type="application/xml",headers={"Cache-Control":"public, max-age=3600"})
