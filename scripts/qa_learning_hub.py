"""Browser QA for read-only learning hub; no external traffic or database."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.web import app
from app.modules.learning.catalog import CATEGORIES

def main():
    with TestClient(app) as client,sync_playwright() as p:
        browser=p.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        def route(r):
            response=client.get(r.request.url)
            r.fulfill(status=response.status_code,body=response.content,headers={k:v for k,v in response.headers.items() if k not in ("content-length","content-encoding")})
        page.route("https://testserver/**",route)
        base="https://testserver"
        viewports=[(w,844) for w in (320,360,390,430,768,1024,1366,1440,1920)]+[(844,390),(1024,768)]
        checks=0
        def verify_layout():
            w=page.viewport_size["width"]
            assert page.evaluate("document.documentElement.scrollWidth")<=w,(page.url,w)
            assert page.evaluate("""() => [...document.querySelectorAll('main a, main button, main input, main select')].filter(e=>e.getClientRects().length).every(e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=43})"""),(page.url,w,"control bounds")
            assert page.evaluate("""() => {const a=[...document.querySelectorAll('.hub-card:not([hidden])')].map(e=>e.getBoundingClientRect());return a.every((r,i)=>a.slice(i+1).every(s=>r.right<=s.left+1||s.right<=r.left+1||r.bottom<=s.top+1||s.bottom<=r.top+1))}"""),(page.url,w,"card overlap")
            page.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)")
            assert page.evaluate("window.scrollY+innerHeight>=document.documentElement.scrollHeight-2"),(page.url,w,"vertical reach")
        page.goto(base+"/learning-hub")
        expect(page.locator(".hub-card")).to_have_count(5)
        for w,h in viewports:
            page.set_viewport_size({"width":w,"height":h});verify_layout();checks+=1
        page.set_viewport_size({"width":390,"height":844})
        page.locator("#hub-search").fill("software engineering")
        expect(page.locator(".hub-card:visible")).to_have_count(1)
        page.locator("#hub-group").select_option("career")
        expect(page.locator("#hub-empty")).to_be_visible()
        page.locator("#hub-clear").click()
        expect(page.locator("#hub-search")).to_be_focused()
        expect(page.locator(".hub-card:visible")).to_have_count(5)
        page.get_by_role("link",name="Explore Software Engineering").click()
        expect(page.locator("h1")).to_have_text("Software Engineering")
        for w,h in viewports:
            page.set_viewport_size({"width":w,"height":h});verify_layout();checks+=1
        page.set_viewport_size({"width":390,"height":844})
        page.locator("#topic-menu>summary").click()
        expect(page.locator(".topic-tree")).to_be_visible()
        branch=page.locator(".topic-branch").filter(has=page.get_by_text("Object-oriented programming",exact=True)).first
        branch.locator("summary").click()
        branch.get_by_role("link",name="Encapsulation",exact=True).click()
        expect(page.locator("h1")).to_have_text("Encapsulation & Access Control")
        expect(page.locator("#topic-menu")).not_to_have_attribute("open","")
        for w,h in viewports:
            page.set_viewport_size({"width":w,"height":h})
            if w < 1024:
                page.get_by_role("button",name="Topics",exact=True).click()
            expect(page.locator('.topic-tree a[aria-current="page"]')).to_be_visible()
            expect(page.locator('.topic-tree a[aria-current="page"]')).to_have_text("Encapsulation")
            verify_layout();checks+=1
            if w >= 1024:
                assert page.locator(".topic-sidebar").bounding_box()["x"]<page.locator(".topic-main").bounding_box()["x"]
            else:
                page.get_by_role("button",name="Lesson",exact=True).click()
                expect(page.locator(".topic-sidebar")).to_be_hidden()
        page.set_viewport_size({"width":390,"height":844})
        page.reload()
        expect(page.locator("h1")).to_have_text("Encapsulation & Access Control")
        expect(page.locator("#topic-menu")).not_to_have_attribute("open","")
        page.get_by_role("button",name="Topics",exact=True).focus()
        page.keyboard.press("Enter")
        expect(page.locator("#topic-menu")).to_have_attribute("open","")
        expect(page.locator('.topic-tree a[aria-current="page"]')).to_be_visible()
        print("NESTED TOPIC DEEP LINK, RELOAD, KEYBOARD DISCLOSURE AND RESPONSIVE SIDEBAR PASS",flush=True)
        for c in CATEGORIES:
            assert page.goto(base+"/learning-hub/"+c.slug).status==200
            expect(page.locator("h1")).to_have_text(c.name)
            verify_layout();checks+=1
        page.get_by_role("link",name="Open general guides").click()
        expect(page.locator("#star-method")).to_be_visible()
        assert not errors,errors
        print(f"LEARNING HUB: {checks} viewport checks, search/filter/empty/reset, 10 category routes, guide navigation; zero JS errors",flush=True)
        browser.close()
if __name__=="__main__":main()
