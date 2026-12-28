"""Shared exact Stitch public shell for dedicated product pages."""
from fastapi.responses import HTMLResponse
from app.seo import metadata
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill
from html import escape
import re

def render_exact_public(path,title,page_name,content,styles,scripts,*,article=False,status=200,allowed=True,compact_footer=False):
    shell=template("stitch-public-exact-shell.html")
    if compact_footer:
        footer=template("stitch-error-footer.html")
        shell=re.sub(r'<footer id="footer"[^>]*>.*?</footer>',lambda _:footer,shell,count=1,flags=re.S)
    # The common header has no static authenticated user or fake profile.
    def active(m):
        href=m.group(1);css=m.group(2)
        if href!=("/articles" if article and path.startswith("/articles/") else path):return m.group(0)
        return '<a href="'+href+'" class="'+css.replace("text-ink-muted hover:text-ink","text-ink bg-surface-white")+'" aria-current="page">'
    shell=re.sub(r'<a href="([^"]+)" class="([^"]*font-body text-label-sm text-ink-muted hover:text-ink)"\s*>',active,shell)
    result=fill(shell,{
        "TITLE":escape(title),"META":metadata(path,title,allowed=allowed and status==200,article=article),
        "PUBLIC_PAGE":escape(page_name,quote=True),"CONTENT":content,"PAGE_STYLES":styles,"PAGE_SCRIPTS":scripts,
    })
    return HTMLResponse(result,status_code=status,headers={"Cache-Control":"no-store"})
