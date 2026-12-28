from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from tests import test_guest_security_readiness as fx

fixture = fx.GuestSecurityReadiness()
fixture.setUp()
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width":390,"height":844}, reduced_motion="reduce")
        def bridge(route):
            u = urlsplit(route.request.url)
            if u.hostname != "testserver":
                return route.abort()
            response = fixture.owner.request(route.request.method, u.path+("?" + u.query if u.query else ""),
                headers=route.request.all_headers(),content=route.request.post_data_buffer,follow_redirects=False)
            route.fulfill(status=response.status_code,headers={k:v for k,v in response.headers.items() if k not in ("content-length","content-encoding","transfer-encoding")},body=response.content)
        context.route("**/*",bridge)
        page=context.new_page()
        errors=[]
        page.on("pageerror",lambda error:errors.append(type(error).__name__))
        widths=[(320,720),(360,780),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,768)]
        checks=0
        for route in ("/privacy","/terms","/cookies","/help"):
            page.goto(fx.ORIGIN+route)
            expect(page.locator("main")).to_be_visible()
            if route=="/help":
                page.locator("[aria-controls='answer-data-policy']").click()
                expect(page.locator("#answer-data-policy")).to_contain_text("usage metadata")
            for w,h in widths:
                page.set_viewport_size({"width":w,"height":h})
                page.evaluate("document.fonts.ready")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(route,w,h)
                checks+=1
        assert not errors,"Browser page errors"
        print(f"PASS: {checks} privacy/terms/cookies/help viewport checks; FAQ link and disclosure rendered.")
        browser.close()
finally:
    fixture.doCleanups()
