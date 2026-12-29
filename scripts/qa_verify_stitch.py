"""Disposable browser-only QA for the exact Stitch verification layout."""
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
import json,time
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base
from app.db.session import build_engine
from app.core.config import Settings

ORIGIN="https://testserver"

def main():
    with TemporaryDirectory(prefix="ic-verify-qa-") as d:
        path=Path(d)/"qa.sqlite"
        engine=build_engine(Settings("test",ORIGIN,"","sqlite:///"+path.as_posix()))
        Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(path,ORIGIN)
        try:
            with TestClient(app,base_url=ORIGIN) as client,sync_playwright() as p:
                registration=client.post("/api/v1/auth/register",headers={"Origin":ORIGIN},json={"name":"Example Candidate","email":"verify-example@example.com","password":"Test-password-123"})
                assert registration.status_code==202
                email,code=app.state.mailer.messages[-1]
                challenge={"email":email,"challenge_id":registration.json()["challenge_id"],"expiresAt":int(time.time()*1000)+600000}
                browser=p.chromium.launch(executable_path=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",headless=True)
                try:
                    def serve(route):
                        q=route.request
                        if not q.url.startswith(ORIGIN+"/"):
                            route.abort();return
                        r=client.request(q.method,q.url,headers={k:v for k,v in q.headers.items() if k not in ("host","content-length","accept-encoding")},content=q.post_data_buffer,follow_redirects=False)
                        route.fulfill(status=r.status_code,headers={k:v for k,v in r.headers.items() if k not in ("content-length","content-encoding","transfer-encoding")},body=r.content)
                    def context(pending=None):
                        c=browser.new_context(viewport={"width":1280,"height":1024},reduced_motion="reduce")
                        c.route("**/*",serve)
                        if pending:
                            c.add_init_script("if(location.pathname==='/verify-email') sessionStorage.setItem('ic_verification',"+json.dumps(json.dumps(pending))+");")
                        return c
                    c=context(challenge);page=c.new_page()
                    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
                    page.goto(ORIGIN+"/verify-email?view=guest-report&id="+"a"*32,wait_until="networkidle")
                    expect(page.locator("#panel-otp")).to_be_visible()
                    expect(page.locator("#otp-target-email")).to_have_text(email)
                    assert page.locator("#expiry-timer").inner_text()!="--:--"
                    assert page.locator('a#open-edit-email-btn').get_attribute("href")=="/register?view=guest-report&id="+"a"*32
                    page.screenshot(path=str(Path(gettempdir())/"ic-verify-desktop.png"),full_page=True)
                    panel=page.locator('section[aria-labelledby="verify-heading"]').bounding_box()
                    title=page.locator("#verify-heading").bounding_box()
                    assert title["y"]-panel["y"]<48, (title,panel,"Stitch form begins at card top")
                    for w,h in [(320,568),(390,844),(768,1024),(1024,768),(1280,1024),(1366,768),(1920,1080),(844,390)]:
                        page.set_viewport_size({"width":w,"height":h})
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),w
                        assert page.locator("#verify-submit-btn").is_visible(),w
                    page.set_viewport_size({"width":390,"height":844})
                    page.screenshot(path=str(Path(gettempdir())/"ic-verify-mobile.png"),full_page=True)
                    page.locator("#verify-submit-btn").click()
                    expect(page.locator("#otp-incomplete-err")).to_be_visible()
                    wrong="000000" if code!="000000" else "111111"
                    page.locator("#otp-1").fill(wrong)
                    page.locator("#verify-submit-btn").click()
                    expect(page.locator("#otp-invalid-banner")).to_be_visible()
                    expect(page.locator("#otp-invalid-detail")).to_contain_text("Invalid or expired")
                    assert page.locator(".otp-box[aria-invalid=true]").count()==6
                    page.locator("#otp-1").fill(code)
                    expect(page.locator("#otp-invalid-banner")).to_be_hidden()
                    page.locator("#verify-submit-btn").click()
                    page.wait_for_url("**/login?view=guest-report&id="+"a"*32)
                    assert not errors,errors
                    c.close()
                    c=context(dict(challenge,expiresAt=0));page=c.new_page()
                    page.goto(ORIGIN+"/verify-email")
                    expect(page.locator("#otp-no-challenge")).to_be_visible()
                    expect(page.locator("#otp-gate-message")).to_contain_text("no longer active")
                    expect(page.locator("#panel-otp")).to_be_hidden()
                    assert page.locator("#otp-gate-signup").get_attribute("href")=="/register"
                    c.close()
                    c=context();page=c.new_page();page.goto(ORIGIN+"/verify-email")
                    expect(page.locator("#otp-no-challenge")).to_be_visible()
                    expect(page.locator("#otp-expired-banner")).to_be_hidden()
                    expect(page.locator("#panel-otp")).to_be_hidden()
                    c.close()
                finally:browser.close()
        finally:app.state.engine.dispose()
    print("PASS verify desktop layout, 8 responsive sizes, incomplete/invalid/valid/expired/no-challenge, retained report intent. No email sent.")

if __name__=="__main__":main()
