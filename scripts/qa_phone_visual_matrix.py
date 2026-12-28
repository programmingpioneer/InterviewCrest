"""Responsive phone and tablet geometry; synthetic account and call states in an isolated TestClient."""
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category,User,utcnow,CandidateWorkspaceProfile,WorkspaceSharedSession
from app.modules.auth.service import issue_session
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES, ARTICLES

BASE="https://testserver"; H={"Origin":BASE}; OUT=Path(gettempdir())/"ic-phone-visual-matrix"
PUBLIC=["/","/features","/role-tracks","/feedback","/how-it-works","/articles","/help","/about","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices","/login","/register","/forgot-password","/reset-password","/verify-email","/guest/setup"]+["/articles/"+s for s in ARTICLES]
def main():
 OUT.mkdir(exist_ok=True)
 with TemporaryDirectory() as t:
  path=Path(t)/"db.sqlite";engine=create_engine("sqlite:///"+path.as_posix());Base.metadata.create_all(engine);engine.dispose()
  app=create_connected_app(path,BASE);app.state.guest_agents=None
  with app.state.session_factory.begin() as db:
   db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
  client=TestClient(app,base_url=BASE,raise_server_exceptions=False)
  findings=[];total=0;routes=0
  try:
   with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",headless=True,args=["--disable-background-networking"])
    context=browser.new_context(viewport={"width":501,"height":850},is_mobile=True,has_touch=True,device_scale_factor=1,reduced_motion="reduce")
    static={}
    def handler(req):
     u=urlsplit(req.request.url)
     if u.hostname!="testserver":return req.abort()
     if u.path.startswith("/v2-static/") and u.path in static:return req.fulfill(**static[u.path])
     headers={k:v for k,v in req.request.headers.items() if k!="cookie"}
     res=client.request(req.request.method,u.path+("?" +u.query if u.query else ""),headers=headers,content=req.request.post_data_buffer,follow_redirects=False)
     payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
     if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
     req.fulfill(**payload)
    context.route("**/*",handler)
    p=context.new_page()
    p.add_init_script("""try{localStorage.setItem("ic:cookie-consent:v1",JSON.stringify({version:1,choice:"essential",expires:Date.now()+86400000}))}catch{}""")
    def ready():
     expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=6000)
     p.evaluate("document.fonts.ready")
    def scan(label):
     nonlocal total,routes
     routes+=1
     import os
     widths=[(320,568),(360,740),(390,844),(430,932),(480,800),(501,850),(551,850),(600,850),(768,1024),(844,390),(1024,768),(1366,768),(1440,900),(1920,1080)] if os.getenv("IC_PHONE_FULL")=="1" else [(501,850),(551,850),(600,850)]
     for w,h in widths:
      p.set_viewport_size({"width":w,"height":h})
      p.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
      result=p.evaluate("""w=>{const v=document.documentElement.clientWidth, visible=e=>{const r=e.getBoundingClientRect();return r.width>1&&r.height>1&&getComputedStyle(e).visibility==="visible"&&!e.closest('[hidden],[aria-hidden=true],.ic-content-skeleton')};const scrollable=e=>{for(let n=e.parentElement;n&&n!==document.body;n=n.parentElement){const s=getComputedStyle(n);if(['auto','scroll'].includes(s.overflowX)&&n.scrollWidth>n.clientWidth+1)return true}return false};let outside=[],clipped=[],textOverflow=[];for(const e of document.querySelectorAll('main :is(a,button,input,select,textarea,h1,h2,h3,p),header :is(a,button),footer a')){if(!visible(e)||scrollable(e))continue;let r=e.getBoundingClientRect(),n=e.closest('article,main section,#final-cta>div');let limit=n?.getBoundingClientRect();const label=(e.id||e.textContent.trim().replace(/\\s+/g,' ').slice(0,55)||e.tagName);if(r.left<-2||r.right>v+2)outside.push(label);if(limit&&(r.right>limit.right+2||r.left<limit.left-2))clipped.push(label);if(e.matches('h1,h2,h3,p,a,button')&&e.children.length===0&&e.scrollWidth>e.clientWidth+3&&getComputedStyle(e).textOverflow!=='ellipsis')textOverflow.push(label)}return {layout:v,inner:innerWidth,scroll:document.documentElement.scrollWidth,outside:outside.slice(0,8),clipped:clipped.slice(0,8),textOverflow:textOverflow.slice(0,8)}}""",w)
      total+=1
      if result["scroll"]>w+1 or result["inner"]>w+1 or result["outside"] or result["clipped"] or result["textOverflow"]:findings.append((label,w,h,result))
      if w==501 and not label.startswith(("report-tab:","selected-","focus:")):
       p.evaluate("scrollTo(0,0)")
       p.screenshot(path=str(OUT/((label.strip("/").replace("/","-") or "home")+"-501.png")))
     p.set_viewport_size({"width":501,"height":850})
    def visit(route,expected=200):
     res=p.goto(BASE+route,wait_until="domcontentloaded")
     if res.status!=expected:
      findings.append((route,"HTTP",res.status));return
     ready();scan(route)
    for route in PUBLIC:visit(route)
    visit("/guest/setup")
    for card in p.locator(".level-card").all():
     card.click();scan("selected-level:"+str(card.get_attribute("data-level")))
    for i,card in enumerate(p.locator(".mode-card").all()):
     card.click();scan("selected-mode:"+str(i))
    for i,chip in enumerate(p.locator(".focus-chip").all()):
     if chip.is_visible():chip.click();scan("focus:"+str(i))
    p.set_viewport_size({"width":390,"height":844});scan("mobile-configure")
    p.set_viewport_size({"width":1366,"height":768})
    # Synthetic voice session, score, account and report; never touch real preview database.
    client.get("/guest/setup")
    with app.state.session_factory() as db:
     from sqlalchemy import select
     role=db.scalar(select(Category.id).where(Category.slug=="data-analyst"))
    res=client.post("/api/v1/guest-interviews",headers=H,json={"attempt":str(uuid4()),"role":role,"level":"entry","focus":"balanced","article":"clear-wording","live":False,"duration_seconds":60})
    assert res.status_code==201
    sid=res.json()["url"].rsplit("/",1)[-1];api="/api/v1/guest-interviews/"+sid
    assert client.post(api+"/begin",headers=H,json={}).status_code==200
    visit("/guest/studio/"+sid)
    assert client.post(api+"/answer",headers=H,json={"index":0,"text":"I explained the result and checked the evidence.","capture":"voice","duration_ms":6000}).status_code==200
    assert client.post(api+"/finish",headers=H,json={}).status_code==200
    visit("/guest/score/"+sid)
    with app.state.session_factory.begin() as db:
     user=User(name="QA Candidate",email="fixture@example.com",password_hash="fixture",role="candidate",verified_at=utcnow());db.add(user);db.flush();token=issue_session(db,user)
    client.cookies.set("ic_session",token)
    claim=client.post(api+"/claim",headers=H,json={});assert claim.status_code==200
    full=claim.json()["url"]
    visit(full)
    tabs=p.locator(".report-tab-btn")
    assert tabs.count()==11
    expect(tabs.filter(visible=True)).to_have_count(1)
    for i,tab in enumerate(tabs.all()):
     if not tab.is_visible():
      p.locator("#report-sections-toggle").click()
      expect(tabs.filter(visible=True)).to_have_count(11)
     tab.click()
     expect(tab).to_have_attribute("aria-selected","true")
     expect(tabs.filter(visible=True)).to_have_count(1)
     scan("report-tab:"+str(i))
    p.locator("#report-sections-toggle").click()
    expect(tabs.filter(visible=True)).to_have_count(11)
    scan("report-categories-expanded")
    if p.locator("#report-sections-toggle").get_attribute("aria-expanded")=="true":p.locator("#report-sections-toggle").click()
    for route in ("/guest/history","/profile/me","/settings","/profile/public-preview","/account/delete","/my-progress"):visit(route)
    with app.state.session_factory.begin() as db:
     from sqlalchemy import select
     candidate=db.scalar(select(User).where(User.email=="fixture@example.com"))
     profile=db.get(CandidateWorkspaceProfile,candidate.id)
     if profile is None:
      profile=CandidateWorkspaceProfile(user_id=candidate.id,handle="qa-candidate",public_enabled=True);db.add(profile)
     else:profile.handle="qa-candidate";profile.public_enabled=True
     db.add(WorkspaceSharedSession(user_id=candidate.id,guest_id=sid))
    visit("/u/qa-candidate")
    browser.close()
  finally:client.close();app.state.engine.dispose()
 import json
 (OUT/"contrast.json").write_text(json.dumps({"states":routes,"layout_checks":total,"findings":findings},indent=2),encoding="utf-8")
 print("PHONE VISUAL MATRIX",routes,"rendered states",total,"layout checks",len(findings),"findings",flush=True)
 for item in findings[:70]:print(item,flush=True)
 assert not findings, len(findings)
 print("PHONE MATRIX PASS",OUT)


if __name__=="__main__":main()
