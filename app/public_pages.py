"""Public product pages. Fixed route allowlist; no provider calls or user data."""
from pathlib import Path
from html import escape
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

ROOT=Path(__file__).resolve().parent/"templates"
router=APIRouter()
PAGES={
"/":("Interview preparation, built around you","public-home.html"),
"/features":("Features","public-features.html"),
"/how-it-works":("How it works","public-how.html"),
"/text-interview":("Text Interview","public-text.html"),
"/live-interview":("Live Interview","public-live.html"),
"/about":("About InterviewCrest","public-about.html"),
}
NAV=(("/features","Features"),("/how-it-works","How it works"),("/learning-hub","Learning Hub"),("/text-interview","Text Interview"),("/live-interview","Live Interview"))

def public_page(path):
    title,filename=PAGES[path]
    nav="".join('<a href="'+url+'"'+(' aria-current="page"' if url==path else '')+'>'+escape(label)+'</a>' for url,label in NAV)
    base=(ROOT/"public-base.html").read_text(encoding="utf-8")
    content=(ROOT/filename).read_text(encoding="utf-8")
    return HTMLResponse(base.replace("{{TITLE}}",escape(title)).replace("{{NAV}}",nav).replace("{{CONTENT}}",content),headers={"Cache-Control":"no-store"})

def register(path):
    def render():
        return public_page(path)
    router.add_api_route(path,render,methods=["GET"],include_in_schema=False,name="public_"+path.strip("/").replace("-","_"))
for path in PAGES:
    if path!="/":register(path)
