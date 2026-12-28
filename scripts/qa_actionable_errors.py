"""Actual login UI in isolated Edge; synthetic HTTP failures and local account only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright, expect
from app.connected_web import create_connected_app
from app.db.models import Base

BASE="https://testserver"
CREDS={"email":"actionable@example.com","password":"synthetic password 456"}
with TemporaryDirectory() as tmp:
    db=Path(tmp)/"errors.sqlite"
    engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
    app=create_connected_app(db,BASE)
    client=TestClient(app,base_url=BASE)
    try:
        prefix="/api/v1/auth/"
        reg=client.post(prefix+"register",headers={"Origin":BASE},json={**CREDS,"name":"Error QA"})
        assert reg.status_code==202,reg.status_code
        pending=reg.json()
        code=app.state.mailer.messages[-1][1]
        assert client.post(prefix+"verify",headers={"Origin":BASE},json={"email":CREDS["email"],"challenge_id":pending["challenge_id"],"code":code}).status_code==200
        with sync_playwright() as pw:
            b=pw.chromium.launch(channel="msedge",headless=True)
            ctx=b.new_context(viewport={"width":390,"height":844})
            fake=[None]
            assets={}
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                if u.path==prefix+"login" and fake[0] is not None:
                    if fake[0]=="offline":return r.abort("internetdisconnected")
                    code=fake[0]
                    return r.fulfill(status=code,content_type="application/json",body='{"detail":"SQL private token diagnostics"}')
                if u.path.startswith("/v2-static/") and u.path in assets:
                    return r.fulfill(**assets[u.path])
                response=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                payload=dict(status=response.status_code,headers={k:v for k,v in response.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=response.content)
                if u.path.startswith("/v2-static/") and response.status_code==200:assets[u.path]=payload
                r.fulfill(**payload)
            ctx.route("**/*",route);page=ctx.new_page()
            page.goto(BASE+"/login")
            page.locator("#ic-cookie-banner .secondary").click()
            layout=0
            for route_path in ("/login","/register"):
                page.goto(BASE+route_path)
                for w,h in ((320,640),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)):
                    page.set_viewport_size({"width":w,"height":h})
                    google=page.locator(".ic-google-option").first
                    expect(google).to_be_visible()
                    email=page.locator("input[name=email]").first
                    g,e=google.bounding_box(),email.bounding_box()
                    assert g["y"]+g["height"]<=e["y"],(route_path,w,h,g,e)
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),(route_path,w,h)
                    layout+=1
            page.set_viewport_size({"width":390,"height":844})
            page.goto(BASE+"/login")
            status=page.locator("#login-status")
            def submit():
                page.locator("#connected-login input[name=email]").fill(CREDS["email"])
                page.locator("#connected-login input[name=password]").fill(CREDS["password"])
                page.locator("#connected-login button[type=submit]").click()
            for mode,expected in [(401,"Check your email and password"),(503,"temporarily unavailable"),(429,"Wait a few minutes"),("offline","Check your connection")]:
                fake[0]=mode;submit()
                expect(status).to_contain_text(expected)
                assert "SQL private token" not in page.locator("body").inner_text()
                toast=page.locator(".ic-toast-error").first
                expect(toast).to_be_visible()
                rect=toast.bounding_box();assert rect["width"]<=390 and rect["x"]>=0,rect
                toast.locator(".ic-toast-dismiss").click()
            fake[0]=None;submit()
            page.wait_for_url(BASE+"/")
            expect(page.locator(".ic-toast-success").first).to_contain_text("Signed in",timeout=5000)
            b.close()
            print(f"PASS: {layout} Google-first login/signup viewport checks (disabled fixture), 4 actionable auth error cases with compact mobile notification and real login success redirect/toast")
    finally:
        client.close();app.state.engine.dispose()
