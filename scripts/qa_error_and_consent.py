"""Offline-intercepted real Edge QA for status screens and consent/network UI."""
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base

URL="https://testserver"
OUT=Path(gettempdir())/"ic-error-consent-qa"
CODES=(400,401,403,404,408,429,500,501,502,503,504,505)


def main(*,banners_only=False):
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory() as temp:
        path=Path(temp)/"qa.sqlite"
        engine=create_engine("sqlite:///"+path.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(path,URL)
        @app.get("/qa-error/{code}")
        def error(code:int):raise HTTPException(code,"qa-fault",headers={"Retry-After":"60"} if code==429 else None)
        client=TestClient(app,base_url=URL,raise_server_exceptions=False)
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",headless=True,args=["--disable-background-networking"])
                context=browser.new_context()
                static_cache={}
                def route_request(route):
                    u=urlsplit(route.request.url)
                    if u.hostname!="testserver":return route.abort()
                    if u.path.startswith("/v2-static/") and u.path in static_cache:
                        return route.fulfill(**static_cache[u.path])
                    response=client.request(route.request.method,u.path+("?" +u.query if u.query else ""),headers=route.request.headers,content=route.request.post_data_buffer,follow_redirects=False)
                    payload=dict(status=response.status_code,headers={k:v for k,v in response.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=response.content)
                    if u.path.startswith("/v2-static/") and response.status_code==200:static_cache[u.path]=payload
                    route.fulfill(**payload)
                context.route("**/*",route_request)
                page=context.new_page()
                page.set_viewport_size({"width":390,"height":844})
                page.goto(URL+"/")
                expect(page.locator("#ic-cookie-banner")).to_be_visible(timeout=5000)
                banner=page.locator("#ic-cookie-banner").bounding_box()
                assert banner["y"]>350,banner
                expect(page.get_by_role("button",name="Essential only")).to_be_visible()
                expect(page.locator("[data-ic-content-skeleton]")).to_have_count(0)
                expect(page.locator("#ic-cookie-banner")).to_have_css("opacity","1")
                page.screenshot(path=str(OUT/"cookie-mobile.png"),full_page=False)
                page.evaluate("localStorage.setItem('ic:guest-audio', 'fixture-optional')")
                page.get_by_role("button",name="Essential only").click()
                assert page.evaluate("localStorage.getItem('ic:guest-audio')===null")
                expect(page.locator("#ic-cookie-banner")).to_be_hidden()
                assert not page.evaluate("window.ICCookieConsent.allowsPreferences()")
                page.reload()
                expect(page.locator("#ic-cookie-banner")).to_be_hidden()
                page.goto(URL+"/cookies")
                page.get_by_role("button",name="Cookie settings").click()
                expect(page.locator("#ic-cookie-banner")).to_be_visible()
                page.get_by_role("button",name="Allow preferences").click()
                assert page.evaluate("window.ICCookieConsent.allowsPreferences()")
                page.goto(URL+"/")
                context.set_offline(True)
                expect(page.locator("#ic-network-banner")).to_be_visible()
                expect(page.locator("#ic-network-banner")).to_contain_text("offline",ignore_case=True)
                expect(page.locator("[data-ic-content-skeleton]")).to_have_count(0)
                expect(page.locator("#ic-network-banner")).to_have_css("opacity","1")
                b=page.locator("#ic-network-banner").bounding_box();h=page.locator("header").first.bounding_box();assert b["y"]>=h["y"]+h["height"]-2,(b,h)
                page.screenshot(path=str(OUT/"offline-mobile.png"),full_page=False)
                context.set_offline(False)
                expect(page.locator("#ic-network-banner")).to_contain_text("Back online",timeout=8000)
                expect(page.locator("#ic-network-banner")).to_be_hidden(timeout=8000)
                screenshots=0;checks=0
                for code in (() if banners_only else CODES):
                    views=[(390,844),(1280,1024)] if code not in (404,500) else [(320,640),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1280,1024),(1366,768),(1440,900),(1920,1080),(844,390)]
                    for width,height in views:
                        page.set_viewport_size({"width":width,"height":height})
                        result=page.goto(URL+f"/qa-error/{code}")
                        assert result.status==code
                        expect(page.locator(".ic-error-card")).to_be_visible()
                        page.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot') && !document.querySelector('[data-ic-content-skeleton]')")
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),(code,width)
                        assert page.locator(".ic-error-card h1").inner_text()
                        if code in (404,500) and width in (390,1280):
                            page.screenshot(path=str(OUT/f"error-{code}-{width}.png"),full_page=True);screenshots+=1
                        checks+=1
                browser.close()
                print(f"PASS {checks} HTTP-state browser checks, cookie choices persisted, offline/reconnect status; {screenshots} screenshots: {OUT}")
        finally:client.close();app.state.engine.dispose()


if __name__=="__main__":
    import sys
    main(banners_only="--banners-only" in sys.argv)
