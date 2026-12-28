"""Isolated actual browser UI; no external Google, mail, or staging database calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, parse_qs, urlencode
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright, expect
from app.db.models import Base, Category
from app.db.session import build_session_factory
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.integrations.google_oidc import GoogleIdentity
from app.staging_product import build_staging_product

BASE="https://testserver"
EMAIL="fixture@gmail.com"
SIZES=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]
class Provider:
    def authorization_url(self,state,nonce,verifier):
        return "https://accounts.google.com/o/oauth2/v2/auth?"+urlencode({"state":state})
    def exchange(self,code,verifier,nonce):
        assert code=="fixture-code"
        return GoogleIdentity("fixture-google-sub",EMAIL,"Google QA")
with TemporaryDirectory() as temp:
    engine=create_engine("sqlite:///"+(Path(temp)/"qa.sqlite").as_posix())
    Base.metadata.create_all(engine)
    factory=build_session_factory(engine)
    with factory.begin() as db:db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
    app=build_staging_product(factory,b"x"*32,BASE,object(),[EMAIL],google_provider=Provider(),guest_agents=None)
    try:
        with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            context=browser.new_context(viewport={"width":390,"height":844})
            context.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}""")
            assets={}; callback_html=[]
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname=="accounts.google.com":
                    state=parse_qs(u.query)["state"][0]
                    return r.fulfill(status=303,headers={"location":BASE+"/api/v1/auth/google/callback?"+urlencode({"state":state,"code":"fixture-code"})})
                if u.hostname!="testserver":return r.abort()
                if u.path=="/__transition_visual":
                    # Actual verified callback HTML; suppress refresh only for visual inspection.
                    return r.fulfill(status=200,content_type="text/html",body=callback_html[0].replace('content="0;url=', 'content="120;url=',1))

                if u.path.startswith("/v2-static/") and u.path in assets:return r.fulfill(**assets[u.path])
                res=client.request(r.request.method,u.path+("?"+u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                if u.path=="/api/v1/auth/google/callback" and res.status_code==200:callback_html.append(res.text)
                payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding","set-cookie"}},body=res.content)
                if u.path.startswith("/v2-static/") and res.status_code==200:assets[u.path]=payload
                r.fulfill(**payload)
            context.route("**/*",route)
            page=context.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            for path in ("/login","/register"):
                page.goto(BASE+path)
                page.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot')")
                for w,h in SIZES:
                    page.set_viewport_size({"width":w,"height":h})
                    button=page.locator(".ic-google-option");field=page.locator("input[name=email]")
                    expect(button).to_be_visible()
                    rect=button.bounding_box();email=field.bounding_box()
                    assert rect["y"]+rect["height"]<=email["y"],(path,w,rect,email)
                    assert page.evaluate("document.documentElement.scrollWidth")<=w+1,(path,w)
                print("PASS",path,len(SIZES),"Google first / no horizontal overflow",flush=True)
            page.set_viewport_size({"width":390,"height":844})
            page.goto(BASE+"/login")
            start=client.get("/api/v1/auth/google/start",follow_redirects=False)
            assert start.status_code==303
            state=parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
            page.goto(BASE+"/api/v1/auth/google/callback?"+urlencode({"state":state,"code":"fixture-code"}),wait_until="commit")
            page.wait_for_url(BASE+"/",timeout=15000)
            expect(page.locator(".ic-toast-success").first).to_contain_text("Signed in successfully",timeout=7000)
            assert client.get("/api/v1/auth/me").status_code==200
            page.reload()
            expect(page.locator(".ic-toast-success")).to_have_count(0)
            assert not errors,errors
            print("PASS successful verified-provider callback, Home toast and one-time consumption",flush=True)
            page.goto(BASE+"/__transition_visual")
            expect(page.locator(".ic-auth-transition")).to_be_visible()
            for w,h in SIZES:
                page.set_viewport_size({"width":w,"height":h})
                card=page.locator(".ic-auth-transition")
                rect=card.bounding_box()
                assert rect["x"]>=0 and rect["x"]+rect["width"]<=w+1,(w,h,rect)
                assert page.evaluate("document.documentElement.scrollWidth")<=w+1,(w,h)
                expect(card.get_by_role("link",name="Continue to InterviewCrest")).to_be_visible()
            expect(page.locator(".ic-auth-logo")).to_be_visible()
            page.set_viewport_size({"width":390,"height":844})
            from tempfile import gettempdir
            page.screenshot(path=str(Path(gettempdir())/"ic-google-transition-390.png"))
            print("PASS branded Google transition, ten responsive views (refresh paused only in visual fixture)",flush=True)

            browser.close()
    finally:engine.dispose()
