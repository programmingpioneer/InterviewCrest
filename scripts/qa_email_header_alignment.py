"""Email-client fallback geometry; no sends, network or real OTPs."""
import re
from app.integrations.email_templates import render_email
from playwright.sync_api import sync_playwright
from scripts.preview_transactional_emails import SAMPLES
from pathlib import Path

WIDTHS=(320,360,390,430,600,768,1366)
def test():
    failures=[];checks=0
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",headless=True)
        for theme in ("light","dark"):
            page=browser.new_page(color_scheme=theme)
            page.route("http**",lambda route:route.abort())
            for purpose,value in SAMPLES.items():
                for width in WIDTHS:
                    page.set_viewport_size({"width":width,"height":844})
                    html=render_email(purpose,value,"https://staging.example.invalid",synthetic=True).html
                    for mode in ("full","inline"):
                        rendered=html if mode=="full" else re.sub(r"<style>.*?</style>","",html,flags=re.S)
                        page.set_content(rendered)
                        g=page.evaluate("""() => {const p=document.querySelector('.badge-cell span');const r=document.createRange();r.selectNodeContents(p);const lines=Array.from(r.getClientRects());const ys=[...new Set(lines.map(x=>Math.round(x.y)))];const b=p.getBoundingClientRect(),card=document.querySelector('.card').getBoundingClientRect();return {lines:ys.length,overflow:document.documentElement.scrollWidth>innerWidth,badgeInside:b.left>=card.left&&b.right<=card.right,centered:getComputedStyle(p).textAlign==='center'} }""")
                        checks+=1
                        if g["lines"]!=1 or g["overflow"] or not g["badgeInside"] or not g["centered"]:
                            failures.append((theme,purpose,width,mode,g))
            page.close()
        browser.close()
    print("Checks:",checks,"Failures:",len(failures))
    print(failures[:8])
    assert not failures,"Header status badge must stay centered, single line and within layout"
if __name__=="__main__":test()
