"""Verify first paint and delayed verification on local disposable pages."""
from urllib.parse import urlsplit
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright, expect
from tests import test_guest_security_readiness as fx


def main():
    f=fx.GuestSecurityReadiness()
    f.setUp()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            output=Path(tempfile.gettempdir())/"ic-nav-guest-first-paint"
            output.mkdir(exist_ok=True)
            total=0
            for kind in ("guest","stale","authenticated"):
                client=f.client()
                if kind=="stale":
                    client.cookies.set("ic_session","synthetic-invalid")
                elif kind=="authenticated":
                    f.account(client,"navbar-fixture")
                for width,height in ((320,640),(390,844),(768,1024),(1440,900)):
                    ctx=browser.new_context(viewport={"width":width,"height":height},reduced_motion="reduce")
                    ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
                    held=[]
                    def serve(r):
                        u=urlsplit(r.request.url)
                        if u.hostname!="testserver":return r.abort()
                        if u.path=="/api/v1/auth/navbar":
                            held.append(r);return
                        headers=r.request.all_headers();headers.pop("cookie",None)
                        result=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),
                            headers=headers,content=r.request.post_data_buffer,follow_redirects=False)
                        r.fulfill(status=result.status_code,headers={k:v for k,v in result.headers.items()
                            if k not in {"content-length","content-encoding","transfer-encoding","set-cookie"}},body=result.content)
                    ctx.route("**/*",serve)
                    page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(type(e).__name__))
                    for path in ("/","/features","/articles","/help","/guest/setup") if kind=="guest" else ("/",):
                        page.goto(fx.ORIGIN+path,wait_until="domcontentloaded")
                        nav=page.locator("[data-shared-navbar]")
                        for repeat in range(2):
                            page.wait_for_function("document.querySelector('[data-shared-navbar]') !== null")
                            for _ in range(40):
                                if held:break
                                page.wait_for_timeout(50)
                            assert held,(kind,path)
                            expect(nav).to_have_attribute("data-account-state","guest" if kind=="guest" else "pending")
                            expect(nav.locator("[data-account-toggle]")).to_have_count(0)
                            if kind=="guest":
                                expect(nav.locator("[data-account-checking]:visible")).to_have_count(0)
                                expect(nav.locator("[data-ic-session-link]:visible").first).to_be_visible()
                            else:
                                expect(nav.locator("[data-ic-session-link]:visible")).to_have_count(0)
                                assert nav.locator("[data-account-checking]:visible span").first.evaluate(
                                    "e=>getComputedStyle(e).visibility==='hidden'"),kind
                            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                            if path=="/" and repeat==1 and width in (390,1440):
                                nav.screenshot(path=str(output/f"{kind}-{width}-refresh.png"))
                            actual=client.get("/api/v1/auth/navbar")
                            held.pop(0).fulfill(status=actual.status_code,json=actual.json())
                            expect(nav).to_have_attribute("data-account-state","authenticated" if kind=="authenticated" else "guest")
                            if kind=="authenticated":
                                expect(nav.locator("[data-account-toggle]:visible")).to_have_text("N")
                            else:
                                expect(nav.locator("[data-account-toggle]")).to_have_count(0)
                                expect(nav.locator("[data-ic-session-link]:visible").first).to_be_visible()
                            total+=1
                            if repeat==0:page.reload(wait_until="domcontentloaded")
                    assert not errors,errors
                    ctx.close()
            browser.close()
            print(f"PASS {total} first-paint and refresh states; no guest avatar, verified identity only, 6 screenshots")
    finally:
        f.doCleanups()


if __name__=="__main__":
    main()
