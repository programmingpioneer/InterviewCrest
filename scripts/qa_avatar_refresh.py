"""Isolated Edge test of delayed private avatar, owner profile and account switching."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright, expect
from app.connected_web import create_connected_app
from app.db.models import Base, User, CandidateWorkspaceProfile, utcnow
from app.modules.auth.service import issue_session

BASE="https://testserver"
def image(color):
    data=BytesIO();Image.new("RGB",(48,48),color).save(data,"WEBP");return data.getvalue()
with TemporaryDirectory() as tmp:
    db=Path(tmp)/"avatar.sqlite"
    engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
    app=create_connected_app(db,BASE)
    with app.state.session_factory.begin() as s:
        first=User(name="Avatar Owner",email="avatar-owner@example.com",password_hash="unused",verified_at=utcnow())
        second=User(name="Another User",email="avatar-other@example.com",password_hash="unused",verified_at=utcnow())
        s.add_all([first,second]);s.flush()
        s.add_all([CandidateWorkspaceProfile(user_id=first.id,avatar=image("red")),CandidateWorkspaceProfile(user_id=second.id,avatar=image("blue"))])
        first_token=issue_session(s,first);second_token=issue_session(s,second)
    client=TestClient(app,base_url=BASE)
    try:
        with sync_playwright() as pw:
            b=pw.chromium.launch(channel="msedge",headless=True)
            ctx=b.new_context(viewport={"width":390,"height":844})
            ctx.add_cookies([{"name":"ic_session","value":first_token,"domain":"testserver","path":"/","secure":True,"httpOnly":True}])
            held=[];assets={}
            def respond(r):
                u=urlsplit(r.request.url)
                if u.path.startswith("/v2-static/") and u.path in assets:
                    return r.fulfill(**assets[u.path])
                response=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                payload=dict(status=response.status_code,headers={k:v for k,v in response.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=response.content)
                if u.path.startswith("/v2-static/") and response.status_code==200:assets[u.path]=payload
                r.fulfill(**payload)
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                if u.path=="/api/v1/auth/workspace-image/avatar":
                    held.append(r);return
                respond(r)
            ctx.route("**/*",route);p=ctx.new_page()
            avatar=p.locator("[data-account-toggle]:visible")
            def await_photo():
                for _ in range(120):
                    if held:return
                    p.wait_for_timeout(50)
                raise AssertionError("No private avatar request")
            def release():
                await_photo()
                count=len(held)
                while held:
                    try:respond(held.pop(0))
                    except Exception:pass # intentionally aborted by identity change
                return count
            def pixel():
                return avatar.locator("img").evaluate("(img)=>{const c=document.createElement('canvas');c.width=c.height=1;const x=c.getContext('2d');x.drawImage(img,0,0,1,1);return Array.from(x.getImageData(0,0,1,1).data)}")
            for path,slots in (("/profile/me",1),("/settings",2)):
                p.goto(BASE+path,wait_until="domcontentloaded")
                expect(avatar).to_be_visible()
                expect(avatar).to_have_text("AO")
                candidate=p.locator("[data-private-avatar-url]")
                expect(candidate).to_have_count(slots)
                expect(candidate.locator("[data-profile-initials]:visible")).to_have_count(slots)
                assert release()==1,"One scoped private image request per document"
                expect(avatar).to_have_attribute("data-private-avatar-ready","true")
                expect(p.locator('[data-private-avatar-url][data-private-avatar-ready="true"]')).to_have_count(slots)
                assert pixel()[0]>180 and pixel()[2]<60
                for w,h in [(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]:
                    p.set_viewport_size({"width":w,"height":h})
                    expect(avatar).to_have_attribute("data-private-avatar-ready","true")
                    box=avatar.bounding_box()
                    assert box and box["x"]>=0 and box["x"]+box["width"]<=w+1,(path,w,box)
                    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(path,w)
                p.set_viewport_size({"width":390,"height":844})
                assert not held,"Changing viewport must not request the private image again"

                p.reload(wait_until="domcontentloaded")
                expect(avatar).to_have_text("AO")
                expect(candidate.locator("[data-profile-initials]:visible")).to_have_count(slots)
                assert release()==1
                expect(avatar).to_have_attribute("data-private-avatar-ready","true")
            # Switch while a previous identity's private photo is still delayed.
            p.goto(BASE+"/",wait_until="domcontentloaded")
            expect(avatar).to_have_text("AO")
            await_photo()
            ctx.clear_cookies()
            ctx.add_cookies([{"name":"ic_session","value":second_token,"domain":"testserver","path":"/","secure":True,"httpOnly":True}])
            p.evaluate("(()=>{const channel=new BroadcastChannel('ic:auth-state');channel.postMessage('changed');channel.close()})()")
            expect(avatar).to_have_text("AU")
            for _ in range(120):
                if len(held)>=2:break
                p.wait_for_timeout(50)
            assert len(held)>=2,"New scoped request must follow changed identity"
            while held:
                try:respond(held.pop(0))
                except Exception:pass
            expect(avatar).to_have_attribute("data-private-avatar-ready","true")
            assert pixel()[2]>180 and pixel()[0]<60
            # Failed media should show initials and retry on next safe account revalidation.
            p.reload(wait_until="domcontentloaded")
            expect(avatar).to_have_text("AU")
            await_photo()
            held.pop(0).fulfill(status=503,body="Unavailable")
            expect(avatar).to_have_text("AU")
            p.wait_for_timeout(200)
            p.evaluate("window.dispatchEvent(new Event('ic:account-profile-updated'))")
            assert release()==1
            expect(avatar).to_have_attribute("data-private-avatar-ready","true")
            assert pixel()[2]>180 and pixel()[0]<60
            avatar.click()
            p.get_by_role("button",name="Sign Out",exact=True).click()
            p.wait_for_url(BASE+"/login")
            expect(p.locator("[data-shared-navbar]")).to_have_attribute("data-account-state","guest")
            expect(avatar).to_have_count(0)
            p.goto(BASE+"/",wait_until="domcontentloaded")
            expect(p.locator("[data-shared-navbar]")).to_have_attribute("data-account-state","guest")
            expect(avatar).to_have_count(0)
            assert not held
            b.close()
            print("PASS: delayed private avatar, one request per document, owner/settings reload, two real session identities, sign-out; 390x844 Edge")
    finally:
        client.close();app.state.engine.dispose()
