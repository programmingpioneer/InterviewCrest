"""Actual Edge, disposable local app; no cloud data or user server."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base

BASE="https://testserver"
with TemporaryDirectory() as tmp:
    db=Path(tmp)/"motion.sqlite"
    engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
    app=create_connected_app(db,BASE)
    try:
        with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            ctx=browser.new_context(viewport={"width":1366,"height":768})
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-seen:v1','1')}catch{}""")
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                res=client.request(r.request.method,u.path+("?"+u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
            ctx.route("**/*",route)
            page=ctx.new_page();page.goto(BASE+"/")
            main=page.locator("main");expect(main).to_have_class(__import__("re").compile("ic-ambient-surface"))
            tint=main.evaluate("e=>getComputedStyle(e).getPropertyValue('--ic-pointer-tint').trim()")
            assert tint=="rgba(37,99,235,.16)",("Home pointer tint is not enhanced",tint)
            for w,h in [(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]:
                page.set_viewport_size({"width":w,"height":h})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
            page.set_viewport_size({"width":1366,"height":768})
            page.mouse.move(70,300);page.wait_for_timeout(80)
            assert main.evaluate("e=>e.style.getPropertyValue('--ic-pointer-x')")
            page.mouse.down();expect(page.locator(".ic-pointer-pulse")).to_have_count(1)
            page.mouse.up();expect(page.locator(".ic-pointer-pulse")).to_have_count(0,timeout=2000)
            page.emulate_media(reduced_motion="reduce");page.mouse.click(70,300)
            expect(page.locator(".ic-pointer-pulse")).to_have_count(0)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.goto(BASE+"/features")
            assert main.evaluate("e=>getComputedStyle(e).getPropertyValue('--ic-pointer-tint').trim()")!="rgba(37,99,235,.16)"
            mobile=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
            mobile.route("**/*",route);phone=mobile.new_page();phone.goto(BASE+"/")
            phone.dispatch_event("main","pointerdown",{"pointerType":"touch","button":0,"isPrimary":True})
            expect(phone.locator(".ic-pointer-pulse")).to_have_count(0)
            print("PASS Home enhanced glow, click pulse cleanup, reduced motion, non-home isolation and touch suppression")
            browser.close()
    finally:app.state.engine.dispose()
