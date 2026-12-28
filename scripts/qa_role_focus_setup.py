"""Browser acceptance: role-specific focus, compact context and responsive fit."""
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright, expect
from app.connected_web import create_connected_app
from app.db.models import Base, Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
BASE="https://testserver"
with TemporaryDirectory() as tmp:
    db=Path(tmp)/"focus.sqlite"; engine=create_engine("sqlite:///"+db.as_posix()); Base.metadata.create_all(engine); engine.dispose()
    app=create_connected_app(db, BASE)
    with app.state.session_factory.begin() as s:
        s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
    try:
        with TestClient(app,base_url=BASE) as client, sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            ctx=browser.new_context(viewport={"width":390,"height":844},has_touch=True,is_mobile=True)
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            fail_focus=[False]
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver": return r.abort()
                if u.path.endswith("/focus-options") and fail_focus[0]:
                    fail_focus[0]=False
                    return r.fulfill(status=503,content_type="application/json",body="{\"detail\":\"Temporary failure\"}")
                res=client.request(r.request.method,u.path+("?"+u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
            ctx.route("**/*",route);page=ctx.new_page()
            errors=[];page.on("pageerror", lambda e:errors.append(str(e)))
            page.goto(BASE+"/guest/setup")
            search=page.locator("#guest-role-search")
            search.fill("Doctor")
            expect(page.get_by_role("option",name="Doctor",exact=True)).to_be_visible(timeout=3500)
            expect(page.get_by_role("option",name="General Physician",exact=True)).to_be_visible()
            page.screenshot(path=str(Path.home()/"AppData/Local/Temp/ic-role-suggestions-mobile.png"))
            page.get_by_role("option",name="Doctor",exact=True).click()
            expect(page.locator("#summary-role")).to_have_text("Doctor")
            expect(page.locator("#interview-context")).to_be_visible()
            page.locator("#interview-context").fill("Patient communication")
            expect(page.locator("#custom-context-count")).to_have_text("21 / 400")
            expect(page.locator("#summary-interview-instructions")).to_contain_text("Patient communication")
            expect(page.locator("#focus-options-status")).to_contain_text("tailored",timeout=12000)
            expect(page.locator(".focus-chip").first).to_be_visible()
            assert all("SQL" not in t for t in page.locator(".focus-chip").all_text_contents())
            assert page.locator(".focus-chip").count()>=3
            expect(page.locator(".focus-chip[aria-pressed=true]")).to_have_count(1)
            page.locator(".focus-chip").nth(1).click()
            expect(page.locator(".focus-chip[aria-pressed=true]")).to_have_count(1)
            for w,h in [(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]:
                page.set_viewport_size({"width":w,"height":h})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
                assert page.locator(".focus-chip[aria-pressed=true]").count()==1
            page.screenshot(path=str(Path(tmp)/"desktop.png"))
            page.set_viewport_size({"width":390,"height":844})
            page.locator("#role-focus-options").scroll_into_view_if_needed()
            page.screenshot(path=str(Path.home()/"AppData/Local/Temp/ic-role-focus-options-mobile.png"))
            page.locator("#guest-role-search").scroll_into_view_if_needed()
            page.screenshot(path=str(Path.home()/"AppData/Local/Temp/ic-role-focus-mobile.png"))
            search.fill("Data Analyst")
            page.get_by_role("option",name="Data Analyst",exact=True).click()
            expect(page.locator("#summary-role")).to_have_text("Data Analyst")
            expect(page.locator("#focus-options-status")).to_contain_text("tailored",timeout=12000)
            expect(page.locator("#interview-context")).not_to_be_visible()
            expect(page.locator(".focus-chip[aria-pressed=true]")).to_have_count(1)
            assert page.locator("input[name=custom_role]").input_value()==""
            assert any("SQL" in t for t in page.locator(".focus-chip").all_text_contents())
            search.fill("Teacher")
            fail_focus[0]=True
            page.get_by_role("option",name="Teacher",exact=True).click()
            expect(page.locator("#focus-options-retry")).to_be_visible()
            assert page.locator(".focus-chip").count()==0
            expect(page.locator("#enter-room-btn")).to_have_attribute("aria-disabled","true")
            page.locator("#focus-options-retry").click()
            expect(page.locator("#focus-options-status")).to_contain_text("tailored",timeout=12000)
            assert any("Teaching" in t for t in page.locator(".focus-chip").all_text_contents())
            page.goto(BASE+"/guest/setup?article=star")
            expect(page.locator("#focus-options-status")).to_contain_text("tailored",timeout=12000)
            assert any("STAR" in t for t in page.locator(".focus-chip").all_text_contents())
            assert not errors,errors
            print("PASS: exact custom suggestion, related title, mobile context counter, role-specific focus, one choice, curated reset, failure/retry, article focus, 11 viewports")
            browser.close()
    finally: app.state.engine.dispose()
