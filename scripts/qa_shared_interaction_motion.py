"""Isolated browser acceptance for shared interaction motion, without real accounts."""
from pathlib import Path
import sys,json
from uuid import uuid4
from datetime import timedelta
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category,User,GuestInterview,InterviewSession,utcnow
from app.modules.auth.service import issue_session
from tests.test_guest_progress import state
from sqlalchemy import select
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES,ARTICLES
BASE="https://testserver"
PUBLIC=["/","/features","/how-it-works","/role-tracks","/feedback","/about","/help","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices","/articles"]+["/articles/"+s for s in ARTICLES]
AUTH=["/login","/register","/verify-email","/forgot-password","/reset-password"]
SIZES=[(320,568),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]
OUT=Path(gettempdir())/"ic-shared-motion-qa";OUT.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp:
 db=Path(tmp)/"motion.sqlite";engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
 app=create_connected_app(db,BASE);app.state.guest_agents=None
 with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
 try:
  with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
   b=pw.chromium.launch(channel="msedge",headless=True)
   static={}
   def route(r):
    u=urlsplit(r.request.url)
    if u.hostname!="testserver":return r.abort()
    if u.path.startswith("/v2-static/") and u.path in static:return r.fulfill(**static[u.path])
    res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
    payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
    if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
    r.fulfill(**payload)
   def context(**kwargs):
    c=b.new_context(viewport={"width":1366,"height":768},**kwargs);c.route("**/*",route)
    c.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
    return c
   errors=[];ctx=context();p=ctx.new_page();p.on("pageerror",lambda e:errors.append(str(e)))
   p.goto(BASE+"/features")
   expect(p.locator(".ic-ambient-surface")).to_have_count(1)
   r=p.locator("main").bounding_box();x=min(100,r["x"]+r["width"]-10);y=max(150,r["y"]+40)
   p.mouse.move(x,y);p.mouse.down()
   expect(p.locator(".ic-pointer-pulse")).to_have_count(1)
   p.mouse.up();expect(p.locator(".ic-pointer-pulse")).to_have_count(0,timeout=1500)
   expect(p.locator(".ic-pointer-glow")).to_have_attribute("data-visible","true")
   assert p.locator(".ic-pointer-glow").evaluate("e=>getComputedStyle(e).pointerEvents")== "none"
   count=0
   for path in ([] if ("--quick" in sys.argv or "--private-only" in sys.argv) else PUBLIC+AUTH+["/guest/setup"]):
    response=p.goto(BASE+path,wait_until="domcontentloaded");assert response.status==200,(path,response.status)
    expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=6000)
    expect(p.locator(".ic-ambient-surface")).to_have_count(1)
    for w,h in SIZES:
     p.set_viewport_size({"width":w,"height":h})
     assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(path,w,h)
     count+=1
    p.set_viewport_size({"width":1366,"height":768})
   p.goto(BASE+"/guest/setup")
   card=p.locator("#mode-full-card");card.hover();p.wait_for_timeout(250)
   assert card.evaluate("e=>getComputedStyle(e).outlineStyle")=="solid"
   rect=card.bounding_box();card.click();expect(card).to_have_attribute("aria-pressed","true")
   new=card.bounding_box();assert abs(rect["width"]-new["width"])<1 and abs(rect["height"]-new["height"])<1
   card.screenshot(path=str(OUT/"selected-mode.png"))
   # No glow or pulse when motion is reduced, even on a real mouse click.
   p.emulate_media(reduced_motion="reduce");p.mouse.move(100,200);p.mouse.down()
   expect(p.locator(".ic-pointer-pulse")).to_have_count(0)
   assert p.locator(".ic-pointer-glow").get_attribute("data-visible")!="true"
   p.mouse.up()
   touch=context(has_touch=True,is_mobile=True);q=touch.new_page();q.set_viewport_size({"width":390,"height":844});q.goto(BASE+"/guest/setup")
   q.evaluate("""()=>{window.motionPulseCount=0;new MutationObserver(records=>{for(const r of records)for(const n of r.addedNodes)if(n.classList?.contains('ic-pointer-pulse'))motionPulseCount++}).observe(document.body,{childList:true})}""")
   q.locator("#mode-full-card").tap();expect(q.locator("#mode-full-card")).to_have_attribute("aria-pressed","true")
   assert q.evaluate("window.motionPulseCount")==1,"touch click should produce a single pulse"
   expect(q.locator(".ic-pointer-pulse")).to_have_count(0,timeout=1500)
   assert q.locator(".ic-pointer-glow").get_attribute("data-visible")!="true"
   print("Public/auth layout checks:",count,flush=True)
   if "--quick" not in sys.argv:
    with app.state.session_factory.begin() as dbs:
     category=dbs.scalar(select(Category).where(Category.slug=="software-engineering"))
     role=category.id
     owner=User(name="Motion QA",email="motion-qa@example.com",password_hash="unused",verified_at=utcnow());dbs.add(owner);dbs.flush()
     token=issue_session(dbs,owner)
    h={"Origin":BASE}
    client.get("/guest/setup")
    session=client.post("/api/v1/guest-interviews",headers=h,json={"attempt":str(uuid4()),"role":role,"level":"entry","focus":"balanced","article":"","live":False,"duration_seconds":60})
    assert session.status_code==201,session.text
    sid=session.json()["url"].rsplit("/",1)[-1];api="/api/v1/guest-interviews/"+sid
    assert client.post(api+"/begin",headers=h,json={}).status_code==200
    assert client.post(api+"/answer",headers=h,json={"index":0,"text":"I validate the input and check the result before saving.","capture":"voice"}).status_code==200
    assert client.post(api+"/finish",headers=h,json={}).status_code==200
    p.emulate_media(reduced_motion="no-preference")
    assert p.goto(BASE+"/guest/score/"+sid,wait_until="domcontentloaded").status==200
    expect(p.locator(".ic-ambient-surface")).to_have_count(1)
    for w,hgt in SIZES:
     p.set_viewport_size({"width":w,"height":hgt})
     assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),("quick score",w,hgt)
     count+=1
    client.cookies.set("ic_session",token)
    assert client.post(api+"/claim",headers=h,json={}).status_code==200
    assert client.post("/api/v1/auth/workspace-profile",json={"name":"Motion QA","handle":"motion.qa"},headers=h).status_code==200
    assert client.post("/api/v1/auth/workspace-sharing",json={"enabled":True,"session_ids":[]},headers=h).status_code==200
    p.emulate_media(reduced_motion="no-preference")
    paths=["/guest/history","/my-progress","/profile/me","/settings","/profile/public-preview","/u/motion.qa","/account/delete","/guest/report/"+sid]
    for path in paths:
     response=p.goto(BASE+path,wait_until="domcontentloaded");assert response.status==200,(path,response.status)
     expect(p.locator(".ic-ambient-surface")).to_have_count(1)
     for w,hgt in SIZES:
      p.set_viewport_size({"width":w,"height":hgt})
      assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(path,w,hgt)
      count+=1
     p.set_viewport_size({"width":1366,"height":768})
    print("Signed workspace/report routes:",len(paths),flush=True)
   assert not errors,errors
   print(f"PASS: {count} layouts, shared cursor and pulse, hover/selected geometry, touch, reduced motion.",flush=True)
   b.close()
 finally:app.state.engine.dispose()
