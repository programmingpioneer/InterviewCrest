"""Isolated destination skeleton, mobile readability, spacing and touch QA."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tempfile import TemporaryDirectory,gettempdir
from time import sleep
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

BASE="https://testserver"
SIZES=[(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]
OUT=Path(gettempdir())/"ic-final-responsive-qa";OUT.mkdir(exist_ok=True)
with TemporaryDirectory() as tmp:
 db=Path(tmp)/"qa.sqlite";e=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(e);e.dispose()
 with patch.dict("os.environ",{"IC_CLOUD_ACCESS_MODE":"login","IC_GUEST_TRIAL_LIMIT":"1","IC_BETA_ACCESS_CODE":""}):
  app=create_connected_app(db,BASE)
 app.state.guest_agents=None
 with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
 client=TestClient(app,base_url=BASE);static={};slow=[False];trial=[False]
 def route(r):
  u=urlsplit(r.request.url)
  if u.hostname!="testserver":return r.abort()
  if u.path.startswith("/v2-static/") and u.path in static:return r.fulfill(**static[u.path])
  if slow[0] and u.path=="/features":sleep(.4)
  if trial[0] and u.path=="/api/v1/guest-interviews" and r.request.method=="POST":
   return r.fulfill(status=401,content_type="application/json",body='{"error":"guest_trial_used"}')
  res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
  payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
  if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
  r.fulfill(**payload)
 findings=[];errors=[]
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(channel="msedge",headless=True)
   ctx=b.new_context(viewport={"width":390,"height":844},has_touch=True,is_mobile=True);ctx.route("**/*",route)
   ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}
   window.probe={boot:false,route:0,geometry:0,pulse:0};
   new MutationObserver(records=>{
    const main=document.querySelector('#main');
    if(main&&document.documentElement.hasAttribute('data-ic-page-boot')&&getComputedStyle(main,'::before').content!=='none')probe.boot=true;
    for(const r of records)for(const n of r.addedNodes){
     if(n.classList?.contains('ic-route-skeleton')){probe.route++;sessionStorage.setItem('ic-qa-route-skeleton','1')}
     if(n.classList?.contains('ic-content-skeleton'))probe.geometry++;
     if(n.classList?.contains('ic-pointer-pulse'))probe.pulse++;
    }
   }).observe(document,{subtree:true,childList:true,attributes:true,attributeFilter:['data-ic-page-boot']})""")
   p=ctx.new_page();p.on("pageerror",lambda e:errors.append(type(e).__name__))
   def ready():
    expect(p.locator("html[data-ic-page-boot],.ic-content-skeleton")).to_have_count(0,timeout=6000)
    p.evaluate("document.fonts.ready")
   p.goto(BASE+"/guest/setup");ready()
   m=p.evaluate("probe");print("Setup skeleton",m,flush=True)
   # Warm or quickly loaded fonts must not trigger a forced skeleton.
   # Delayed-font geometry is covered by qa_loading_feedback_contract.
   if m["boot"] or m["geometry"]>1:findings.append(("setup skeleton",m))
   for w,h in SIZES:
    p.set_viewport_size({"width":w,"height":h});p.evaluate("scrollTo({top:0,behavior:'instant'})")
    m=p.evaluate("""()=>{const q=s=>document.querySelector(s),r=s=>q(s).getBoundingClientRect(),kids=[...q('#ic-config-summary').children],last=kids.at(-1).getBoundingClientRect(),first=kids[0].getBoundingClientRect(),col=r('#summary-panel'),form=r('#guest-setup'),foot=r('#footer'),msg=r('#guest-message');return {width:document.documentElement.scrollWidth,gap:Math.round(last.top-first.bottom),bottom:Math.round(foot.top-Math.max(col.bottom,form.bottom)),emptyStatus:Math.round(msg.height)}}""")
    print("Setup",w,h,m,flush=True)
    layout=p.evaluate("""()=>{const mode=document.querySelector('section[aria-labelledby=mode-heading]'),voice=document.querySelector('.ic-voice-settings'),notice=document.querySelector('#guest-setup>div.font-body.text-body-sm'),kids=[...mode.children],r=e=>e.getBoundingClientRect(),css=getComputedStyle(notice);return {modeGap:Math.round(r(kids[1]).top-r(kids[0]).bottom),voiceGap:Math.round(r(voice).top-(mode.contains(voice)?r(kids[1]).bottom:r(mode).bottom)),noticePadding:parseFloat(css.paddingTop),noticeBorder:parseFloat(css.borderTopWidth)}}""")
    print("Configure card spacing",w,h,layout,flush=True)
    if layout["modeGap"]>28 or layout["voiceGap"]>32 or layout["noticePadding"]<10 or layout["noticeBorder"]<1:findings.append(("Configure card spacing",w,h,layout))
    if (w,h) in [(1366,768),(1440,900),(1920,1080)]:p.screenshot(path=str(OUT/f"configure-{w}.png"),full_page=True)
    if m["width"]>w+1 or m["gap"]>32 or m["bottom"]>48 or m["emptyStatus"]>1:findings.append(("setup",w,h,m))
    if (w,h)==(398,650):p.screenshot(path=str(OUT/"configure-398.png"),full_page=True)
   # Render the actual hosted consent/access copy using a display-only fake.
   app.state.guest_agents=SimpleNamespace(cloud_plan_enabled=True)
   try:
    for w,h in [(1366,768),(390,844)]:
     p.set_viewport_size({"width":w,"height":h});p.goto(BASE+"/guest/setup");ready()
     panel=p.locator(".ic-config-consent")
     expect(panel.get_by_role("checkbox",name="Use cloud AI feedback")).to_be_visible()
     expect(panel.locator("#beta-access-hint a")).to_have_attribute("href","/login")
     expect(panel.locator("#guest-trial-hint")).to_be_visible()
     assert p.evaluate("document.documentElement.scrollWidth")<=w+1
     p.screenshot(path=str(OUT/f"configure-hosted-{w}.png"),full_page=True)
     print("Hosted consent rendered",w,h,flush=True)
   finally:app.state.guest_agents=None
   p.set_viewport_size({"width":390,"height":844});p.goto(BASE+"/guest/setup");ready()
   p.locator("#mode-full-card").tap();expect(p.locator("#mode-full-card")).to_have_attribute("aria-pressed","true")
   p.wait_for_timeout(80)
   if p.evaluate("probe.pulse")!=1:findings.append(("touch pulse",p.evaluate("probe.pulse")))
   p.locator("main h1").tap();p.wait_for_timeout(80)
   if p.evaluate("probe.pulse")!=2:findings.append(("background touch pulse",p.evaluate("probe.pulse")))
   p.emulate_media(reduced_motion="reduce");p.locator("main h1").tap()
   if p.evaluate("probe.pulse")!=2:findings.append(("reduced motion tap",p.evaluate("probe.pulse")))
   p.emulate_media(reduced_motion="no-preference")
   p.goto(BASE+"/");ready()
   for w,h in SIZES:
    p.set_viewport_size({"width":w,"height":h});p.evaluate("scrollTo({top:0,behavior:'instant'})")
    m=p.evaluate("""()=>{const text=[...document.querySelectorAll('main p,main article li')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility==='visible'&&e.textContent.trim().length>45);return {overflow:document.documentElement.scrollWidth,copy:text.map(e=>({size:parseFloat(getComputedStyle(e).fontSize),line:parseFloat(getComputedStyle(e).lineHeight),t:e.textContent.trim().slice(0,28)})).sort((a,b)=>a.size-b.size).slice(0,5)}}""")
    print("Home",w,h,m,flush=True)
    if m["overflow"]>w+1 or (w<=600 and any(t["size"]<14 or t["line"]<t["size"]*1.45 for t in m["copy"])):findings.append(("home readability",w,h,m))
    if (w,h)==(398,650):p.screenshot(path=str(OUT/"home-398.png"),full_page=True)
   p.set_viewport_size({"width":390,"height":844})
   p.evaluate("scrollTo({top:0,behavior:'instant'})")
   old=p.evaluate("probe.pulse")
   cdp=ctx.new_cdp_session(p)
   cdp.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":195,"y":590}]})
   for y in (560,520,470,420,350,290):
    cdp.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":195,"y":y}]})
    p.wait_for_timeout(17)
   cdp.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]})
   p.wait_for_timeout(300)
   if p.evaluate("probe.pulse")!=old or p.evaluate("scrollY")<=0:findings.append(("scroll touch",old,p.evaluate("probe.pulse"),p.evaluate("scrollY")))
   assert p.locator(".ic-motion-grid").evaluate("e=>getComputedStyle(e,'::before').animationName")=="none"
   p.set_viewport_size({"width":1366,"height":768});slow[0]=True
   link=p.locator("header a[href='/features']:visible").first
   expect(link).to_be_visible()
   link.click();p.wait_for_url("**/features");ready();m=p.evaluate("probe");print("Nav skeleton",m,flush=True)
   if m["route"] or m["boot"] or p.evaluate("sessionStorage.getItem('ic-qa-route-skeleton')"):findings.append(("navigation skeleton",m))
   p.set_viewport_size({"width":390,"height":844});p.goto(BASE+"/guest/setup");ready();trial[0]=True
   p.evaluate("""()=>{window.ICSetupReadiness={report:()=>true};window.icLiveVoicePreference=()=>({voice_id:'fixture'});window.ICCamera={ready:()=>true};window.ICMicCheck={ready:()=>true};window.ICSetupDevices={speakerReady:()=>true};window.ICCloudVoice={setupReady:()=>true};document.querySelector('#enter-room-btn').disabled=false;document.querySelector('#guest-setup').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));}""")
   expect(p.locator("#guest-message")).to_have_text("Your free interview is used. Sign in to start another interview.")
   expect(p.locator("#guest-trial-signin")).to_have_attribute("href","/login")
   assert p.url.endswith("/guest/setup")
   print("Guest trial sign-in link, no automatic redirect",flush=True)
   print("FINDINGS",findings,flush=True)
   assert not errors,errors
   assert not findings,findings
   b.close()
 finally:app.state.engine.dispose()
