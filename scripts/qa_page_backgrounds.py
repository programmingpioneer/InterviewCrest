"""Public surfaces and responsive layout in isolated Edge; no external services."""
from pathlib import Path
import os,sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
BASE="https://testserver"
ROUTES={
 "/features":"#capabilities-page>section:first-child",
 "/role-tracks":"#role-tracks-page>section:first-child",
 "/feedback":"#feedback-page>section:first-child",
 "/articles":"#articles-directory>section:first-child",
 "/articles/star":"#guide-header",
 "/help":"#help-center>section:first-child"
}
VISUAL="--visual" in sys.argv
OUT=Path(os.environ["TEMP"])/"ic-page-theme-qa"
OUT.mkdir(exist_ok=True)
SIZES=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]
with TemporaryDirectory() as tmp:
    db=Path(tmp)/"theme.sqlite";engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
    app=create_connected_app(db,BASE)
    with app.state.session_factory.begin() as session:session.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
    try:
        with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            ctx=browser.new_context(viewport={"width":1366,"height":768})
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'preferences',expires:Date.now()+86400000}));localStorage.setItem('ic:guided-tour-seen:v1','1');sessionStorage.setItem('ic:guided-tour-seen:v1','1')}catch{}""")
            assets={}
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":return r.abort()
                if u.path.startswith("/v2-static/") and u.path in assets:return r.fulfill(**assets[u.path])
                res=client.request(r.request.method,u.path+("?"+u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
                if u.path.startswith("/v2-static/") and res.status_code==200:assets[u.path]=payload
                r.fulfill(**payload)
            ctx.route("**/*",route);page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            count=0
            if "--headings" in sys.argv:
                page.goto(BASE+"/")
                for w,h in SIZES:
                    page.set_viewport_size({"width":w,"height":h})
                    data=page.evaluate("""()=>[...document.querySelectorAll('#studio h1,#capabilities h2,#feedback h2,#roles h2,#guides h2')].slice(0,5).map(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {center:(r.left+r.right)/2,align:s.textAlign,font:s.fontSize}})""")
                    assert len(data)==5 and all(x["align"]=="center" and abs(x["center"]-w/2)<4 for x in data),(w,data)
                    assert len({x["font"] for x in data[1:]})==1,(w,data)
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
                    count+=1
                print("PASS",count,"consistent Home section headings")
                browser.close()
                raise SystemExit(0)
            for path,selector in ROUTES.items():
                if VISUAL and path not in {"/features","/role-tracks","/feedback","/articles"}:continue
                assert page.goto(BASE+path).status==200
                hero=page.locator(selector).first
                expect(hero).to_be_visible()
                assert hero.evaluate("e=>getComputedStyle(e).backgroundImage.includes('radial-gradient')"),(path,"No themed masthead")
                assert hero.evaluate("e=>getComputedStyle(e,'::before').backgroundImage.includes('linear-gradient')"),(path,"No restrained grid")
                for w,h in ([(390,844),(1366,768)] if VISUAL else SIZES):
                    page.set_viewport_size({"width":w,"height":h});assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(path,w)
                    count+=1
                    if VISUAL:
                        page.evaluate("document.fonts.ready");page.wait_for_timeout(400)
                        page.screenshot(path=OUT/(path.strip("/")+"-"+str(w)+".png"))
            # Supporting pages retain the same cool reading palette, without applying grid to controls.
            for path in ([] if VISUAL else ["/","/about","/how-it-works","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices","/guest/setup","/login","/register","/verify-email","/forgot-password","/reset-password"]):
                assert page.goto(BASE+path).status==200,path
                assert page.evaluate("getComputedStyle(document.body).backgroundColor") not in {"rgba(0, 0, 0, 0)","rgb(0, 0, 0)"},path
                for w,h in [(390,844),(1366,768)]:
                    page.set_viewport_size({"width":w,"height":h});assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(path,w)
                    count+=1
            assert not errors,errors
            print("PASS",count,"viewport checks, themed public mastheads and supporting pages")
            browser.close()
    finally:app.state.engine.dispose()
