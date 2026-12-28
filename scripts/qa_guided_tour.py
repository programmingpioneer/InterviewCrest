"""Isolated product tour acceptance. No real user data or device permission."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, gettempdir
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright, expect
from app.connected_web import create_connected_app
from app.db.models import Base, Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

BASE="https://testserver"
SIZES=[(320,568),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]
def main():
    with TemporaryDirectory() as t:
        db=Path(t)/"tour.sqlite"; engine=create_engine("sqlite:///"+db.as_posix())
        Base.metadata.create_all(engine); engine.dispose()
        app=create_connected_app(db,BASE); app.state.guest_agents=None
        with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        client=TestClient(app,base_url=BASE)
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel="msedge",headless=True,args=["--disable-background-networking"])
                ctx=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
                static={}; writes=[]
                def route(r):
                    u=urlsplit(r.request.url)
                    if u.hostname!="testserver":return r.abort()
                    if r.request.method!="GET":writes.append((r.request.method,u.path))
                    if u.path.startswith("/v2-static/") and u.path in static:return r.fulfill(**static[u.path])
                    res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
                    payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
                    if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
                    r.fulfill(**payload)
                ctx.route("**/*",route)
                ctx.add_init_script("""window.tourMediaRequests=0;navigator.mediaDevices.getUserMedia=()=>{window.tourMediaRequests++;return Promise.reject(Error('unexpected media request'))};""")
                p=ctx.new_page(); errors=[]; p.on("pageerror",lambda e:errors.append(str(e)))
                if "--menu-only" in sys.argv:
                    from app.db.models import User,utcnow
                    from app.modules.auth.service import issue_session
                    with app.state.session_factory.begin() as db:
                        user=User(name="Tour fixture",email="tour@example.com",password_hash="fixture",role="candidate",verified_at=utcnow());db.add(user);db.flush();token=issue_session(db,user)
                    client.cookies.set("ic_session",token)
                    p.add_init_script("""sessionStorage.setItem("ic:guided-tour-dismissed:v1","1");sessionStorage.setItem("ic:guided-tour-seen:v1","1");localStorage.setItem("ic:cookie-consent:v1",JSON.stringify({version:1,choice:"preferences",expires:Date.now()+86400000}));""")
                    p.goto(BASE+"/settings")
                    expect(p.locator("#ic-tour-settings-card")).to_have_count(0)
                    expect(p.locator("#ic-tour-replay")).to_have_count(0)
                    for w,h in [(320,568),(390,844),(1366,768),(844,390)]:
                        p.set_viewport_size({"width":w,"height":h})
                        p.locator("[data-account-toggle]:visible").click()
                        button=p.locator(".ic-account-menu:visible").get_by_role("button",name="Start Tour",exact=True)
                        expect(button).to_be_visible()
                        assert button.bounding_box()["height"]>=44,(w,h)
                        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
                        p.keyboard.press("Escape")
                    p.locator("[data-account-toggle]:visible").click()
                    p.locator(".ic-account-menu:visible").get_by_role("button",name="Start Tour",exact=True).click()
                    p.wait_for_url(BASE+"/");expect(p.locator("#ic-tour-chooser")).to_be_visible()
                    print("PASS four dropdown layouts, one-click chooser, no Settings or page button")
                    return
                p.goto(BASE+"/")
                chooser=p.locator("#ic-tour-chooser")
                dlg=p.locator("#ic-tour-dialog")
                expect(chooser).to_have_count(0)
                p.get_by_role("button",name="Essential only",exact=True).click()
                expect(chooser).to_be_visible(timeout=6000)
                expect(chooser.get_by_role("radio")).to_have_count(3)
                expect(chooser.get_by_role("radio",name="Get Started",exact=False)).to_have_attribute("aria-checked","true")
                expect(chooser.get_by_role("button",name="Start Get Started Tour",exact=True)).to_be_visible()
                assert p.evaluate("document.activeElement.closest('#ic-tour-chooser')!==null")
                for w,h in SIZES:
                    p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(80)
                    assert chooser.evaluate("""el=>{const r=el.getBoundingClientRect();return r.width>0&&r.left>=0&&r.right<=innerWidth+1&&r.top>=0&&r.bottom<=innerHeight+1&&el.scrollWidth<=el.clientWidth+1&&[...el.querySelectorAll('button')].every(b=>b.getBoundingClientRect().height>=44)}"""),(w,h,"chooser bounds/touch controls")
                    chooser.get_by_role("button",name="Skip, I'll explore myself",exact=True).scroll_into_view_if_needed()
                    if w in (390,1366):
                        out=Path(gettempdir())/"ic-tour-qa";out.mkdir(exist_ok=True);p.screenshot(path=str(out/f"chooser-{w}.png"))
                p.set_viewport_size({"width":390,"height":844})
                chooser.get_by_role("radio",name="Get Started",exact=False).focus()
                p.keyboard.press("ArrowDown")
                expect(chooser.get_by_role("radio",name="Live Interview",exact=False)).to_have_attribute("aria-checked","true")
                chooser.get_by_role("button",name="Start Live Interview Tour",exact=True).click()
                expect(dlg.get_by_role("heading",name="Live Interview",exact=False)).to_be_visible()
                assert p.url.endswith("/")
                expect(dlg.get_by_text("1 of",exact=False)).to_be_visible()
                dlg.get_by_role("button",name="Next",exact=True).click()
                expect(dlg.get_by_text("2 of",exact=False)).to_be_visible()
                dlg.get_by_role("button",name="Back",exact=True).click()
                expect(dlg.get_by_text("1 of",exact=False)).to_be_visible()
                p.keyboard.press("Escape");expect(dlg).not_to_be_visible()
                p.reload();expect(chooser).to_have_count(0)
                expect(p.locator("#ic-tour-replay")).to_have_count(0)
                # No manual replay control on any public or interview page.
                for path in ("/","/help","/features","/role-tracks","/feedback","/articles","/guest/setup","/login","/register"):
                    assert p.goto(BASE+path).status==200,path
                    expect(p.locator("#ic-tour-replay")).to_have_count(0)
                    expect(chooser).to_have_count(0)
                assert p.evaluate("window.tourMediaRequests===0")
                assert not [x for x in writes if x[1].startswith("/api/v1/guest-interviews")],writes
                # Create a genuine disposable session and confirm no replay leaks into its pages.
                from uuid import uuid4
                from sqlalchemy import select
                p.goto(BASE+"/guest/setup")
                with app.state.session_factory() as db:role=db.scalar(select(Category.id).where(Category.slug=="data-analyst"))
                h={"Origin":BASE}
                res=client.post("/api/v1/guest-interviews",headers=h,json={"attempt":str(uuid4()),"role":role,"level":"entry","focus":"balanced","article":"","live":False,"duration_seconds":60})
                assert res.status_code==201,res.text
                sid=res.json()["url"].rsplit("/",1)[-1];api="/api/v1/guest-interviews/"+sid
                p.goto(BASE+"/guest/studio/"+sid)
                expect(p.locator("#ic-tour-replay")).to_have_count(0)
                expect(dlg).to_have_count(0)
                assert client.post(api+"/begin",headers=h,json={}).status_code==200
                assert client.post(api+"/answer",headers=h,json={"index":0,"text":"I explained the result and checked the evidence.","capture":"voice","duration_ms":6000}).status_code==200
                assert client.post(api+"/finish",headers=h,json={}).status_code==200
                p.goto(BASE+"/guest/score/"+sid)
                expect(p.locator("#ic-tour-replay")).to_have_count(0)
                from app.db.models import User,utcnow
                from app.modules.auth.service import issue_session
                with app.state.session_factory.begin() as db:
                    user=User(name="Tour fixture",email="tour@example.com",password_hash="fixture",role="candidate",verified_at=utcnow());db.add(user);db.flush();token=issue_session(db,user)
                client.cookies.set("ic_session",token)
                claim=client.post(api+"/claim",headers=h,json={});assert claim.status_code==200
                for path in (claim.json()["url"],"/guest/history","/profile/me"):
                    assert p.goto(BASE+path).status==200,path
                    expect(p.locator("#ic-tour-replay")).to_have_count(0)
                def replay():
                    p.goto(BASE+"/settings")
                    expect(p.locator("#ic-tour-settings-card")).to_have_count(0)
                    expect(p.locator("#ic-tour-replay")).to_have_count(0)
                    p.set_viewport_size({"width":390,"height":844})
                    p.locator("[data-account-toggle]:visible").click()
                    button=p.locator(".ic-account-menu:visible").get_by_role("button",name="Start Tour",exact=True)
                    expect(button).to_be_visible()
                    button.click()
                    p.wait_for_url(BASE+"/");expect(chooser).to_be_visible()
                    expect(p.locator("#ic-tour-replay")).to_have_count(0)
                replay()
                chooser.get_by_role("radio",name="Results & Progress",exact=False).click()
                chooser.get_by_role("button",name="Start Results & Progress Tour",exact=True).click()
                expect(dlg.get_by_role("heading",name="Results & Progress",exact=False)).to_be_visible()
                dlg.get_by_role("button",name="Skip tour",exact=True).click()
                replay()
                chooser.get_by_role("button",name="Start Get Started Tour",exact=True).click()
                expect(dlg.get_by_role("heading",name="Get Started",exact=False)).to_be_visible()
                dlg.get_by_role("button",name="Open Configure",exact=True).click()
                p.wait_for_url(BASE+"/guest/setup")
                expect(dlg.get_by_role("heading",name="Choose the target role")).to_be_visible()
                expect(p.locator("#ic-tour-replay")).to_have_count(0)
                dlg.get_by_role("button",name="Show on this page",exact=True).click()
                expect(dlg).not_to_be_visible()
                expect(p.locator("#guest-role-search")).to_be_focused()
                assert p.evaluate("window.tourMediaRequests===0")
                replay()
                chooser.get_by_role("button",name="Close tour chooser",exact=True).click()
                expect(chooser).to_have_count(0)
                p.reload();expect(chooser).to_have_count(0)
                assert not errors,errors
                ctx.close();browser.close()
                print(f"Guided tour PASS: {len(SIZES)} dialog layouts, welcome/replay, keyboard/skip/back and real Configure anchor; no media request or session write.")
        finally:client.close();app.state.engine.dispose()

if __name__=="__main__":main()
