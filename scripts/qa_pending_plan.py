"""Real Edge rendering of Phase 1 pending and ready setup, disposable data."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
from app.modules.interviews.plan_worker import process_pending_plans
from tests.test_phase1_custom_plans import PlanAgent,PlanWorkerTests
from tests import test_guest_security_readiness as fx

fixture=PlanWorkerTests()
fixture.setUp()
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        checks=0
        for w,h in [(320,640),(360,720),(390,844),(430,932),(768,1024),(1024,768),
                    (1366,598),(1440,900),(1920,1080),(844,390),(398,650)]:
            provider=PlanAgent()
            sid,_=fixture.setup_pending(provider)
            ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=w<=430,is_mobile=w<=430,
                                   reduced_motion="reduce")
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                response=fixture.client.request(r.request.method,u.path+("?"+u.query if u.query else ""),
                    headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=response.status_code,headers={k:v for k,v in response.headers.items()
                    if k not in {"content-length","content-encoding","transfer-encoding"}},body=response.content)
            ctx.route("**/*",route)
            page=ctx.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(fx.ORIGIN+"/guest/studio/"+sid)
            expect(page.locator("#question-text")).to_have_text("Preparing your interview...",timeout=12000)
            expect(page.locator("#ic-plan-skeleton")).to_be_visible()
            expect(page.locator("#call-start")).to_be_disabled()
            expect(page.locator("#ai-stage-badge-text")).to_have_text("Preparing next")
            assert page.locator("#question-text").get_attribute("aria-live")=="polite"
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h,"overflow")
            if (w,h)==(390,844):
                page.screenshot(path=str(Path.home()/"AppData/Local/Temp/ic-phase1-pending-390.png"))
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(lambda:asyncio.run(process_pending_plans(fixture.factory,provider))).result(15)
            expect(page.locator("#ic-plan-skeleton")).to_be_hidden(timeout=10000)
            expect(page.locator("#question-text")).to_contain_text("artifact")
            expect(page.locator("#call-start")).to_be_enabled()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h,"overflow")
            assert not errors,(w,h,errors)
            ctx.close()
            checks+=2
        browser.close()
        print(f"{checks} pending/ready viewport checks passed")
finally:fixture.doCleanups()
