"""Render cloud opt-in in Configure without calling real model APIs."""
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from tests.test_phase1_custom_plans import PlanAgent,PlanWorkerTests
from tests import test_guest_security_readiness as fx

fixture=PlanWorkerTests();fixture.setUp()
try:
    fixture.fixture.app.state.guest_agents=PlanAgent()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        for w,h in [(320,640),(360,720),(390,844),(430,932),(768,1024),(1024,768),
                    (1366,598),(1440,900),(1920,1080),(844,390),(398,650)]:
            ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=w<=430,is_mobile=w<=430)
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                response=fixture.client.request(r.request.method,u.path+("?"+u.query if u.query else ""),
                    headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=response.status_code,headers={k:v for k,v in response.headers.items()
                    if k not in {"content-length","content-encoding","transfer-encoding"}},body=response.content)
            ctx.route("**/*",route);page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(fx.ORIGIN+"/guest/setup")
            field=page.get_by_role("checkbox",name="Use cloud AI feedback")
            expect(field).to_be_visible()
            expect(field).not_to_be_checked()
            field.scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            if (w,h)==(390,844):
                field.locator("..").locator("..").screenshot(path=str(Path.home()/"AppData/Local/Temp/ic-phase1-consent-390.png"))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
            assert not errors,(w,h,errors)
            ctx.close()
        browser.close()
    print("11 Configure cloud consent viewport checks passed")
finally:fixture.doCleanups()
