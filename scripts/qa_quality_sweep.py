"""Reference-preserving visual regression across the active product routes.

The baseline is the owner-approved deployed source revision, served with its two
unchanged UI assets. All requests stay inside the disposable ASGI test app.
"""
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
from uuid import uuid4
import json,subprocess,sys
from fastapi.testclient import TestClient
from sqlalchemy import create_engine,select
from playwright.sync_api import sync_playwright,expect
from PIL import Image,ImageChops
from app.connected_web import create_connected_app
from app.db.models import Base,Category,User,utcnow
from app.modules.auth.service import issue_session
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES,ARTICLES

BASE="https://testserver"
HEADERS={"Origin":BASE}
REFERENCE="fd48d53f246708c20c8057ef6a56c770faebfe45"
OUT=Path(gettempdir())/("ic-quality-sweep-"+uuid4().hex[:8])
SIZES=[(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(844,390),(1024,768),(1366,768),(1440,900),(1920,1080)]
PUBLIC=["/","/features","/role-tracks","/feedback","/how-it-works","/articles","/help","/about","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices","/login","/register","/forgot-password","/reset-password","/verify-email","/guest/setup"]+["/articles/"+s for s in ARTICLES]
ASSETS=("stitch-loading.js","ic-feedback-ui.js")

def main():
    OUT.mkdir()
    old={name:subprocess.check_output(["git","show",REFERENCE+":app/static/"+name]) for name in ASSETS}
    ledger=[];checks=0;issues=[];browser_errors=[];asset_errors=[]
    with TemporaryDirectory() as tmp:
        db_path=Path(tmp)/"qa.sqlite"
        engine=create_engine("sqlite:///"+db_path.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(db_path,BASE);app.state.guest_agents=None
        with app.state.session_factory.begin() as db:
            db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        try:
            with TestClient(app,base_url=BASE,raise_server_exceptions=False) as client,sync_playwright() as pw:
                browser=pw.chromium.launch(channel="msedge",headless=True,args=["--disable-background-networking","--disable-gpu"])
                cache={}
                def handler(route,baseline):
                    u=urlsplit(route.request.url)
                    if u.hostname!="testserver":return route.abort()
                    key=u.path+("?"+u.query if u.query else "")
                    if u.path.startswith("/v2-static/"):
                        if baseline and u.path.rsplit("/",1)[-1] in old:
                            return route.fulfill(status=200,content_type="application/javascript",body=old[u.path.rsplit("/",1)[-1]])
                        if key in cache:return route.fulfill(**cache[key])
                    r=client.request(route.request.method,key,headers={k:v for k,v in route.request.headers.items() if k!="cookie"},content=route.request.post_data_buffer,follow_redirects=False)
                    payload=dict(status=r.status_code,headers={k:v for k,v in r.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=r.content)
                    if u.path.startswith("/v2-static/") and r.status_code==200:cache[key]=payload
                    route.fulfill(**payload)
                # One renderer rather than two concurrent browser contexts:
                # the Windows QA machine can be memory-constrained.
                selected={"baseline":False}
                after=browser.new_context(viewport={"width":1366,"height":768},reduced_motion="reduce")
                after.route("**/*",lambda r:handler(r,selected["baseline"]))
                after.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
                pa=after.new_page()
                pb=pa
                pa.on("pageerror",lambda e:browser_errors.append(type(e).__name__))
                pa.on("response",lambda r:asset_errors.append((urlsplit(r.url).path,r.status)) if r.status>=400 and "/v2-static/" in r.url else None)
                def ready(p,path):
                    response=p.goto(BASE+path,wait_until="domcontentloaded")
                    assert response.status==200,(path,response.status)
                    p.evaluate("document.fonts.ready")
                    expect(p.locator("html[data-ic-page-boot],.ic-content-skeleton,[data-ic-content-skeleton]")).to_have_count(0,timeout=6000)
                    # Guard against snapshots of the initial hidden pre-layout frame.
                    p.wait_for_function("() => [...document.querySelectorAll('main h1,main h2,main form,main article')].some(e=>getComputedStyle(e).visibility==='visible'&&e.getBoundingClientRect().height>0)",timeout=6000)
                    p.evaluate("scrollTo(0,0)")
                def visit(path,label=None):
                    nonlocal checks
                    label=label or path.strip("/").replace("/","-") or "home"
                    selected["baseline"]=False;pa.set_viewport_size({"width":1366,"height":768});ready(pa,path)
                    for w,h in SIZES:
                        pa.set_viewport_size({"width":w,"height":h})
                        if not pa.evaluate("document.documentElement.scrollWidth<=innerWidth+1"):issues.append([label,w,h,"overflow"])
                        checks+=1
                    for w,h in [(390,844),(1366,768)]:
                        suffix=f"{label}-{w}"
                        paths=[]
                        for prefix,p in (("before",pb),("after",pa)):
                            selected["baseline"]=prefix=="before";p.set_viewport_size({"width":w,"height":h});ready(p,path)
                            target=OUT/(prefix+"-"+suffix+".png")
                            p.screenshot(path=str(target),caret="hide",timeout=20000)
                            paths.append(target)
                        with Image.open(paths[0]) as a,Image.open(paths[1]) as b:
                            diff=ImageChops.difference(a.convert("RGB"),b.convert("RGB"))
                            # Count changed pixels, separate snapshot variance from CSS geometry.
                            changed=sum(1 for pixel in diff.getdata() if any(pixel))
                            fraction=round(changed/(w*h),5)
                        ledger.append({"page":label,"width":w,"height":h,"changed_pixel_fraction":fraction})
                    print("PAGE",label,"11 widths, 2 paired screenshots",flush=True)
                if len(sys.argv)>1:
                    route=sys.argv[1]
                    assert route in PUBLIC,"Only public routes may be isolated"
                    visit(route)
                else:
                    for path in PUBLIC:visit(path)
                    with app.state.session_factory.begin() as db:
                        role=db.scalar(select(Category.id).where(Category.slug=="software-engineering"))
                        owner=User(name="Quality QA",email="quality-synthetic@example.com",password_hash="synthetic fixture",verified_at=utcnow())
                        db.add(owner);db.flush();token=issue_session(db,owner)
                    client.get("/guest/setup")
                    res=client.post("/api/v1/guest-interviews",headers=HEADERS,json={"attempt":str(uuid4()),"role":role,"level":"entry","focus":"balanced","article":"","live":False,"duration_seconds":60})
                    assert res.status_code==201,res.status_code
                    sid=res.json()["url"].rsplit("/",1)[-1];api="/api/v1/guest-interviews/"+sid
                    # Render pre-call room (no capture, real media, or ticking answer deadline).
                    visit("/guest/studio/"+sid,"live-room")
                    assert client.post(api+"/begin",headers=HEADERS,json={}).status_code==200
                    assert client.post(api+"/answer",headers=HEADERS,json={"index":0,"text":"I checked the evidence and explained the result.","capture":"voice","duration_ms":6000}).status_code==200
                    assert client.post(api+"/finish",headers=HEADERS,json={}).status_code==200
                    visit("/guest/score/"+sid,"quick-score")
                    client.cookies.set("ic_session",token)
                    assert client.post(api+"/claim",headers=HEADERS,json={}).status_code==200
                    assert client.post("/api/v1/auth/workspace-profile",json={"name":"Quality QA","handle":"quality.qa"},headers=HEADERS).status_code==200
                    assert client.post("/api/v1/auth/workspace-sharing",json={"enabled":True,"session_ids":[]},headers=HEADERS).status_code==200
                    for path in ["/guest/history","/my-progress","/profile/me","/settings","/profile/public-preview","/u/quality.qa","/account/delete"]:visit(path)
                    visit("/guest/report/"+sid,"full-report")
                browser.close()
        finally:app.state.engine.dispose()
    report={"reference":REFERENCE,"layout_checks":checks,"pages":len(ledger)//2,"pairs":len(ledger),"pixel_differences":ledger,"issues":issues,"browser_errors":browser_errors,"asset_errors":asset_errors}
    (OUT/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("SUMMARY",json.dumps({"layouts":checks,"pages":len(ledger)//2,"pairs":len(ledger),"identical_pairs":sum(x["changed_pixel_fraction"]==0 for x in ledger),"greater_than_one_percent":sum(x["changed_pixel_fraction"]>.01 for x in ledger),"issues":issues,"browser_errors":browser_errors,"asset_errors":asset_errors,"evidence":str(OUT)}),flush=True)
    assert not issues and not browser_errors and not asset_errors
if __name__=="__main__":main()
