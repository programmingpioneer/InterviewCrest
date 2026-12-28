"""Isolated actual mobile browser custom-role and instruction summary checks."""
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
BASE="https://testserver"
with TemporaryDirectory() as temp:
    db=Path(temp)/"custom.sqlite";engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
    app=create_connected_app(db,BASE)
    with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
    try:
        with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            ctx=browser.new_context(viewport={"width":390,"height":844},has_touch=True,is_mobile=True)
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                res=client.request(r.request.method,u.path+("?"+u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
            ctx.route("**/*",route);page=ctx.new_page()
            page.goto(BASE+"/guest/setup");search=page.locator("#guest-role-search")
            search.fill("School Principal")
            custom=page.get_by_role("option",name="School Principal",exact=True)
            expect(custom).to_be_visible()
            custom.click()
            expect(page.locator("#summary-role")).to_have_text("School Principal")
            expect(page.locator("#interview-context")).to_be_visible()
            page.locator("#interview-context").fill("Focus on school leadership and collaboration.")
            expect(page.locator("#summary-interview-instructions")).to_contain_text("School Principal")
            expect(page.locator("#summary-interview-instructions")).to_contain_text("Focus on school leadership and collaboration.")
            for w,h in [(320,568),(390,844),(844,390),(1366,768)]:
                page.set_viewport_size({"width":w,"height":h});assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
            search.fill("Data Analyst");page.get_by_role("option",name="Data Analyst",exact=True).click()
            expect(page.locator("#summary-role")).to_have_text("Data Analyst")
            expect(page.locator("#interview-context")).not_to_be_visible()
            assert page.locator("input[name=custom_role]").input_value()==""
            print("PASS custom selection, context/summary, four responsive layouts and curated reset")
            browser.close()
    finally:app.state.engine.dispose()
