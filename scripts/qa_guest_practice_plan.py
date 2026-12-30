"""Browser QA of private report coaching with a disposable local database."""
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from tests import test_guest_security_readiness as fx


def main():
    f=fx.GuestSecurityReadiness()
    f.setUp()
    try:
        sid,api=f.finish(text="I do not know.")
        f.account(f.owner,"practice-qa")
        assert f.owner.post(api+"/claim",headers=fx.WRITE,json={}).status_code==200
        assert f.outsider.get("/guest/report/"+sid,follow_redirects=False).status_code==404
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                res=f.owner.request(r.request.method,u.path+("?" + u.query if u.query else ""),
                    headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
            page.route("**/*",route)
            url=fx.ORIGIN+"/guest/report/"+sid
            page.goto(url+"#goals")
            expect(page.locator("#panel-goals")).to_be_visible()
            expect(page.locator("[data-practice-drill]")).to_have_count(3)
            for width,height in ((320,640),(390,844),(430,932),(768,1024),(1024,768),(1440,900),(1920,1080)):
                page.set_viewport_size({"width":width,"height":height})
                page.goto(url+"#goals")
                expect(page.locator("#panel-goals")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,"goals")
                if width in (390,1440):
                    page.locator("#panel-goals").screenshot(path=str(Path(tempfile.gettempdir())/f"ic-phase3-goals-{width}.png"))
                button=page.locator("[data-practice-drill] [data-jump-question]").first
                q=button.get_attribute("data-jump-question")
                button.click()
                expect(page.locator("#panel-questions")).to_be_visible()
                card=page.locator("#report-question-"+q)
                expect(card).to_have_js_property("open",True)
                card.locator("[data-answer-tab=improve]").click()
                expect(card.locator("[data-answer-panel=improve]")).to_contain_text("Practice example (fill in your own details)")
                expect(card.locator("[data-answer-panel=improve]")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,"question")
                if width in (390,1440):
                    card.screenshot(path=str(Path(tempfile.gettempdir())/f"ic-phase3-question-{width}.png"))
                card.locator("[data-answer-tab=transcript]").click()
                expect(card.locator("[data-answer-panel=transcript]")).to_contain_text("I do not know.")
                expect(card.locator("[data-answer-panel=improve]")).to_be_hidden()
            assert not errors,errors
            print("PASS 7 responsive goals + 7 answer views; drill links, real saved transcript, owner-only access, four screenshots.")
            browser.close()
    finally:
        f.doCleanups()


if __name__=="__main__":
    main()
