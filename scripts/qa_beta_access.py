"""Actual Edge form flow via disposable ASGI fixture; no external requests."""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from tests.test_beta_access import BetaAccessTests,CODE
from tests import test_guest_security_readiness as fx
fixture=BetaAccessTests();fixture.make()
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        ctx=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        def route(r):
            url=urlsplit(r.request.url)
            if url.hostname!="testserver":return r.abort()
            res=fixture.client.request(r.request.method,url.path+("?" +url.query if url.query else ""),
                headers=r.request.all_headers(),content=r.request.post_data_buffer,follow_redirects=False)
            r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
        ctx.route("**/*",route)
        p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto(fx.ORIGIN+"/beta-access")
        expect(p.locator("#code")).to_be_visible()
        for w,h in [(320,720),(390,844),(430,932),(768,1024),(844,390),(1366,768)]:
            p.set_viewport_size({"width":w,"height":h})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
        p.locator("#code").fill("incorrect")
        p.get_by_role("button",name="Unlock beta").click()
        expect(p.get_by_role("alert")).to_contain_text("Access could not be verified")
        p.locator("#code").fill(CODE)
        p.get_by_role("button",name="Unlock beta").click()
        p.wait_for_url("**/guest/setup",timeout=15000)
        c=next(x for x in ctx.cookies() if x["name"]=="ic_beta_access")
        assert c["secure"] and c["httpOnly"] and c["sameSite"]=="Strict" and CODE not in c["value"]
        assert p.locator("#beta-access-hint").count()==0
        assert not errors,errors
        print("PASS: actual Edge beta form wrong/correct submissions, 6 viewports, signed secure cookie, Configure redirect.")
        browser.close()
finally:fixture.doCleanups()
