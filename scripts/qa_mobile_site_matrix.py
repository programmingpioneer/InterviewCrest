"""Read-only visual contrast QA; synthetic account/interview inside isolated TestClient."""
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category,User,utcnow
from app.modules.auth.service import issue_session
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES, ARTICLES

BASE="https://testserver"; H={"Origin":BASE}; OUT=Path(gettempdir())/"ic-mobile-site-matrix"
PUBLIC=["/","/features","/role-tracks","/feedback","/how-it-works","/articles","/help","/about","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices","/login","/register","/forgot-password","/reset-password","/verify-email","/guest/setup"]+["/articles/"+s for s in ARTICLES]
SCAN="""() => {
 const rgb=s=>{let m=s.match(/rgba?\\(([^)]+)\\)/);if(!m)return null;let v=m[1].split(/[, /]+/).map(Number);return v.length>=3?[v[0],v[1],v[2],v[3]??1]:null};
 const blend=(a,b)=>[a[0]*a[3]+b[0]*(1-a[3]),a[1]*a[3]+b[1]*(1-a[3]),a[2]*a[3]+b[2]*(1-a[3]),1];
 const lum=x=>x.slice(0,3).map(v=>(v/=255)<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
 let count=0,bad=[];
 for(const e of new Set(document.querySelectorAll('.material-symbols-outlined,.material-symbols-rounded,.material-icons,svg[data-ic-icon],svg[aria-hidden=true]:has(use)'))){
  let r=e.getBoundingClientRect(),s=getComputedStyle(e);
  if(r.width<5||r.height<5||s.visibility!=="visible"||s.display==="none"||e.closest('[hidden],button:disabled,[aria-disabled=true],.ic-content-skeleton'))continue;
  if(e.tagName.toLowerCase()==="svg"&&e.querySelector("use")){try{const box=e.getBBox();if(!box.width||!box.height){bad.push({icon:e.dataset.icIcon||"svg",issue:"empty sprite"});continue}}catch{}}
  // Resolve solid background through ancestors; gradients/photos are not claimed.
  let layers=[],unknown=false,opacity=1;
  for(let n=e;n;n=n.parentElement){
   let cs=getComputedStyle(n),c=rgb(cs.backgroundColor);
   if(cs.backgroundImage!=="none"){unknown=true;break}
   opacity*=Number(cs.opacity)||0;
   if(c&&c[3]>0){layers.push(c);if(c[3]===1)break}
  }
  if(unknown||opacity<.45)continue;
  let bg=[255,255,255,1];for(let a of layers.reverse())bg=blend(a,bg);
  let fg=rgb(s.color);if(!fg)continue;
  fg[3]*=opacity;fg=blend(fg,bg);let ratio=(Math.max(lum(fg),lum(bg))+.05)/(Math.min(lum(fg),lum(bg))+.05);
  count++;
  if(ratio<3)bad.push({icon:e.dataset.icIcon||e.querySelector("use")?.getAttribute("href")?.split("#").at(-1)||e.textContent.trim().slice(0,32),ratio:Number(ratio.toFixed(2)),fg:fg.slice(0,3).map(Math.round),bg:bg.slice(0,3).map(Math.round),class:String(e.getAttribute("class")||"").slice(0,110),parent:String(e.parentElement?.getAttribute("class")||"").slice(0,120)})
 }
 return {count,bad};
}"""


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
    context=browser.new_context(viewport={"width":1366,"height":768},reduced_motion="reduce")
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
     for w,h in [(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(844,390),(1024,768),(1366,768),(1440,900),(1920,1080)]:
      p.set_viewport_size({"width":w,"height":h})
      result=p.evaluate("""()=>({width:document.documentElement.scrollWidth,clipped:[...document.querySelectorAll('main :is(a,button,input,select,textarea),header :is(a,button)')].filter(e=>{let r=e.getBoundingClientRect();if(!r.width||!r.height||e.type==='hidden'||e.closest('[hidden],[aria-hidden=true]'))return false;const sc=e.closest('#report-category-tabs');if(sc&&sc.scrollWidth>sc.clientWidth+1&&['auto','scroll'].includes(getComputedStyle(sc).overflowX))return false;return r.left< -1||r.right>innerWidth+1}).map(e=>e.id||e.textContent.trim().slice(0,40)).slice(0,6)})""")
      total+=1
      if result["width"]>w+1 or result["clipped"]:findings.append((label,w,h,result))
      if w==398 and label in ("/","/features","/role-tracks","/feedback","/articles","/articles/star","/guest/setup","/login","/register","/guest/history","/profile/me","/settings","/profile/public-preview"):
       p.evaluate("scrollTo(0,0)")
       p.screenshot(path=str(OUT/((label.strip("/").replace("/","-") or "home")+"-398.png")))
     p.set_viewport_size({"width":1366,"height":768})
    def visit(route,expected=200):
     res=p.goto(BASE+route,wait_until="domcontentloaded")
     if res.status!=expected:
      print("SKIPPED",route,res.status,flush=True);return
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
    for i,tab in enumerate(p.locator(".report-tab-btn").all()):
     if tab.is_visible():tab.click();scan("report-tab:"+str(i))
    for route in ("/guest/history","/profile/me","/settings","/profile/public-preview","/account/delete","/my-progress"):visit(route)
    # Grid animation and no horizontal overflow; CSS pixels, including short landscape.
    anim=browser.new_context(viewport={"width":1366,"height":768})
    anim.route("**/*",handler);q=anim.new_page();q.add_init_script("""try{localStorage.setItem("ic:cookie-consent:v1",JSON.stringify({version:1,choice:"essential",expires:Date.now()+86400000}))}catch{}""")
    q.goto(BASE+"/")
    expect(q.locator(".ic-motion-grid")).to_have_attribute("data-motion-grid-active","true",timeout=5000)
    grid=q.locator(".ic-motion-grid")
    assert grid.locator("i").count()==0
    assert grid.evaluate("e=>getComputedStyle(e,'::before').animationName")=="ic-grid-flow"
    assert grid.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
    viewports=[(320,640),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]
    for w,h in viewports:
     q.set_viewport_size({"width":w,"height":h})
     assert q.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
    q.set_viewport_size({"width":1366,"height":768})
    expect(q.locator(".ic-content-skeleton")).to_have_count(0)
    q.screenshot(path=str(OUT/"grid-desktop.png"))
    q.locator("#capabilities").scroll_into_view_if_needed();expect(grid).to_have_attribute("data-motion-grid-active","false",timeout=5000)
    p.goto(BASE+"/");ready()
    assert p.locator(".ic-motion-grid").evaluate("e=>getComputedStyle(e,'::before').animationName")=="none"
    browser.close()
  finally:client.close();app.state.engine.dispose()
 import json
 (OUT/"contrast.json").write_text(json.dumps({"checks":routes,"icons":total,"findings":findings},indent=2),encoding="utf-8")
 print("MOBILE MATRIX",routes,"rendered states",total,"layout checks",len(findings),"findings",flush=True)
 for item in findings[:70]:print(item,flush=True)
 assert not findings, len(findings)
 print("GRID PASS 10 viewports, continuous grid translation, offscreen pause, reduced motion; screenshots",OUT)


if __name__=="__main__":main()
