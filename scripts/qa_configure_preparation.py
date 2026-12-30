"""Synthetic browser acceptance for Configure-only plan preparation and retry."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from app.modules.interviews.plan_worker import process_pending_plans
from tests.test_phase1_custom_plans import PlanAgent, PlanWorkerTests
from tests import test_guest_security_readiness as fx


def run(browser, width, retry):
    fixture = PlanWorkerTests()
    fixture.setUp()
    agent = PlanAgent()
    fixture.fixture.app.state.guest_agents = agent
    context = browser.new_context(viewport={"width": width, "height": 844}, reduced_motion="reduce")
    context.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(type(error).__name__))
    posts, polls = [], []
    try:
        def route(request):
            u = urlsplit(request.request.url)
            if u.hostname != "testserver":
                return request.abort()
            if u.path == fx.API and request.request.method == "POST":
                payload=json.loads(request.request.post_data)
                assert payload["fast_interview"] is True
                posts.append(payload["attempt"])
            if u.path.endswith("/preparation"):
                assert "/guest/setup" in page.url
                polls.append(u.path)
                if retry and len(polls) == 1:
                    return request.fulfill(status=503, content_type="application/json", body='{"detail":"Temporary failure"}')
                if len(polls) >= (3 if retry else 2):
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        pool.submit(lambda: asyncio.run(process_pending_plans(fixture.factory, agent))).result()
            res = fixture.client.request(request.request.method, u.path + ("?" + u.query if u.query else ""),
                                          headers=request.request.headers, content=request.request.post_data_buffer,
                                          follow_redirects=False)
            request.fulfill(status=res.status_code, headers={k: v for k, v in res.headers.items()
                if k not in {"content-length", "content-encoding", "transfer-encoding"}}, body=res.content)
        context.route("**/*", route)
        page.goto(fx.ORIGIN + "/guest/setup")
        page.locator("#guest-role-search").fill("Museum Curator")
        page.get_by_role("option", name="Museum Curator", exact=True).click()
        expect(page.locator("#focus-options-status")).to_contain_text("tailored")
        page.locator("#interview-context").fill("Artifact conservation")
        page.get_by_role("checkbox", name="Use cloud AI feedback").check()
        # Synthetic device readiness only: actual API, ownership, preparation worker
        # and navigation remain unmocked. No real microphone or provider is used.
        page.evaluate("""()=>{
          window.ICSetupReadiness={report:()=>true,ready:()=>true};
          window.icLiveVoicePreference=()=>({id:'fixture',rate:1});
          window.ICCamera.ready=()=>true;
          window.ICCamera.persistForSession=()=>{};
          window.ICMicCheck.ready=()=>true;
          window.ICSetupDevices.speakerReady=()=>true;
          window.ICLocalSpeech.ensure=async()=> 'available';
          document.querySelector('#enter-room-btn').disabled=false;
          document.querySelector('#guest-setup').requestSubmit();
        }""")
        if retry:
            expect(page.locator("#enter-room-btn")).to_contain_text("Retry preparation", timeout=12000)
            assert "/guest/setup" in page.url
            page.evaluate("""()=>{document.querySelector('#enter-room-btn').disabled=false;
                document.querySelector('#guest-setup').requestSubmit();}""")
        expect(page.locator("#interview-preparation")).to_be_visible(timeout=10000)
        page.wait_for_url("**/guest/studio/*", timeout=20000)
        expect(page.locator("#main")).to_have_attribute("data-fast-interview","true")
        assert len(polls) >= (3 if retry else 2) and agent.calls == 1
        assert len(set(posts)) == 1 and len(posts) == (2 if retry else 1)
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        return {"width": width, "retry": retry, "calls": agent.calls, "polls": len(polls)}
    finally:
        context.close()
        fixture.doCleanups()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        print(json.dumps([run(browser, 1440, False), run(browser, 390, True)]), flush=True)
        browser.close()
