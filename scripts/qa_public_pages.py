"""Edge responsive QA for public pages using only local TestClient responses."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.web import app
from app.public_pages import PAGES

def main():
    with TestClient(app) as client,sync_playwright() as p:
        browser=p.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
        errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
        def bridge(r):
            response=client.get(r.request.url)
            r.fulfill(status=response.status_code,body=response.content,headers={k:v for k,v in response.headers.items() if k not in ("content-length","content-encoding")})
        page.route("https://testserver/**",bridge)
        base="https://testserver"
        sizes=[(w,844) for w in (320,360,390,430,768,1024,1366,1440,1920)]+[(844,390),(1024,768)]
        checks=0
        def layout():
            w=page.viewport_size["width"]
            assert page.evaluate("document.documentElement.scrollWidth")<=w,(page.url,w,"overflow")
            bad=page.evaluate("""() => [...document.querySelectorAll('header a,header button,main a,footer a')].filter(e=>e.getClientRects().length).map(e=>({text:e.textContent.trim(),r:e.getBoundingClientRect().toJSON()})).filter(({r})=>r.left<-1||r.right>innerWidth+1||r.height<43)""")
            assert not bad,(page.url,w,"control bounds",bad)
            assert page.evaluate("""() => {const nodes=[...document.querySelectorAll('header a,header button')].filter(e=>e.getClientRects().length);const a=nodes.map(e=>e.getBoundingClientRect());return a.every((r,i)=>a.slice(i+1).every(s=>r.right<=s.left+1||s.right<=r.left+1||r.bottom<=s.top+1||s.bottom<=r.top+1))}"""),(page.url,w,"header overlap")
            page.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)")
            assert page.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2"),(page.url,w,"vertical reach")
            page.evaluate("window.scrollTo(0,0)")
        for path in PAGES:
            page.set_viewport_size({"width":1440,"height":900})
            assert page.goto(base+path).status==200,path
            expect(page.locator("h1")).to_be_visible()
            for w,h in sizes:
                page.set_viewport_size({"width":w,"height":h})
                if w<=1120:
                    expect(page.locator("#public-nav")).to_be_hidden()
                    page.locator("#public-menu-toggle").click()
                    expect(page.locator("#public-nav")).to_be_visible()
                    layout()
                    page.keyboard.press("Escape")
                    expect(page.locator("#public-nav")).to_be_hidden()
                    expect(page.locator("#public-menu-toggle")).to_be_focused()
                else:expect(page.locator("#public-nav")).to_be_visible()
                layout();checks+=1
        page.set_viewport_size({"width":390,"height":844});page.goto(base)
        page.locator("#public-menu-toggle").click()
        page.locator("#public-nav").get_by_role("link",name="Features",exact=True).click()
        expect(page).to_have_url(base+"/features")
        page.locator("main").get_by_role("link",name="Live Interview",exact=True).click()
        expect(page).to_have_url(base+"/live-interview")
        page.locator("main").get_by_role("link",name="Open interview workspace",exact=True).first.click()
        expect(page).to_have_url(base+"/dashboard")
        assert not errors,errors
        print(f"PUBLIC PAGES: {checks} viewport checks, mobile menu keyboard, separate page links, zero JS errors",flush=True)
        browser.close()
if __name__=="__main__":main()
