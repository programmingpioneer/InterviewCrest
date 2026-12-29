"""Edge Configure login-gate checks with disposable accounts and mocked providers."""
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from tests.test_beta_access import BetaAccessTests
from tests import test_guest_security_readiness as fx

SIZES=((320,640),(360,720),(390,844),(430,932),(768,1024),(1024,768),
       (1366,768),(1440,900),(1920,1080),(844,390),(398,650))
fixture=BetaAccessTests()
fixture.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        checked=0
        for signed_in in (False,True):
            if signed_in:
                fixture.fixture.account(fixture.client,"browser-login-gate")
            for w,h in SIZES:
                ctx=browser.new_context(viewport={"width":w,"height":h},has_touch=w<=430,is_mobile=w<=430)
                ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
                def route(r):
                    u=urlsplit(r.request.url)
                    if u.hostname!="testserver":return r.abort()
                    headers=r.request.all_headers()
                    # TestClient owns the disposable authenticated session.
                    headers.pop("cookie",None)
                    res=fixture.client.request(r.request.method,u.path+("?" +u.query if u.query else ""),
                        headers=headers,content=r.request.post_data_buffer,follow_redirects=False)
                    r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items()
                        if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
                ctx.route("**/*",route)
                page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(type(e).__name__))
                page.goto(fx.ORIGIN+"/guest/setup")
                field=page.get_by_role("checkbox",name="Use cloud AI feedback")
                expect(field).not_to_be_checked()
                hint=page.locator("#beta-access-hint")
                if signed_in:
                    expect(hint).to_have_count(0)
                else:
                    expect(hint.get_by_role("link",name="Sign in")).to_have_attribute("href","/login")
                    hint.scroll_into_view_if_needed()
                    expect(hint).to_be_visible()
                assert page.get_by_text("Unlock beta access",exact=True).count()==0
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(signed_in,w,h)
                assert not errors,(signed_in,w,h,errors)
                ctx.close();checked+=1
        browser.close()
    assert fixture.provider.stt_calls+fixture.provider.tts_calls+fixture.cloud.calls==0
    print(f"PASS: {checked} Configure layout states; login-only hint and consent; zero provider calls.")
finally:
    fixture.doCleanups()
