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
with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
 db=Path(tmp)/"qa.sqlite";e=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(e);e.dispose()
 with patch.dict("os.environ",{"IC_CLOUD_ACCESS_MODE":"login","IC_GUEST_TRIAL_LIMIT":"1","IC_BETA_ACCESS_CODE":""}):
  app=create_connected_app(db,BASE)
 app.state.guest_agents=None
 with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
 client=TestClient(app,base_url=BASE);static={};slow=[False];trial=[False]
 def route(r):
  u=urlsplit(r.request.url)
  if u.hostname!="testserver":return r.abort()
  if u.path=="/v2-static/shared-nav.js":sleep(.4)
  if u.path.startswith("/v2-static/") and u.path in static:return r.fulfill(**static[u.path])
  if slow[0] and u.path=="/features":sleep(.4)
  if trial[0] and u.path=="/api/v1/guest-interviews" and r.request.method=="POST":
   return r.fulfill(status=401,content_type="application/json",body='{"error":"guest_trial_used"}')
  res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
  payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
  if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
  r.fulfill(**payload)

 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="msedge",headless=True)
  ctx=b.new_context(viewport={"width":390,"height":844},has_touch=True,is_mobile=True)
  ctx.route("**/*",route)
  ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}
   window.flash=false;const probe=()=>{const nav=document.querySelector('nav[aria-label="Primary navigation"]'),head=nav?.closest('header');if(nav&&head?.dataset.accountState==='pending'&&innerWidth<=1023&&nav.getBoundingClientRect().height>0&&getComputedStyle(nav).display!=='none')window.flash=true;requestAnimationFrame(probe)};requestAnimationFrame(probe);""")
  p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(type(e).__name__))
  def ready():
   expect(p.locator("html[data-ic-page-boot],.ic-content-skeleton")).to_have_count(0,timeout=6000)
   p.evaluate("document.fonts.ready")
  for route_path in ("/","/how-it-works"):
   p.goto(BASE+route_path);ready()
   for w,h in SIZES:
    p.set_viewport_size({"width":w,"height":h})
    p.wait_for_timeout(80)
    m=p.evaluate("""()=>{const head=document.querySelector('header[data-shared-navbar]'),logo=head.querySelector('img'),nav=head.querySelector('nav[aria-label="Primary navigation"]'), actions=head.querySelector('.ic-exact-account-actions'); return {width:document.documentElement.scrollWidth,nav:getComputedStyle(nav).display,logo:Math.round(logo.getBoundingClientRect().width),gap:Math.round(actions.getBoundingClientRect().left-logo.getBoundingClientRect().right)}}""")
    assert m["width"]<=w+1,(route_path,w,m)
    if w<=1023:assert m["nav"]=="none" and m["gap"]>=-1 and m["logo"]>=150,(route_path,w,m)
    print(route_path,w,h,m,flush=True)
   p.set_viewport_size({"width":398,"height":650});p.reload();ready();assert not p.evaluate("flash")
   p.screenshot(path=str(OUT/(("home" if route_path=="/" else "how")+"-header-398.png")))
   p.locator("#footer").scroll_into_view_if_needed()
   p.evaluate("document.querySelector('#footer').scrollIntoView({block:'start'})")
   p.locator("#footer").screenshot(path=str(OUT/(("home" if route_path=="/" else "how")+"-footer-398.png")))
  p.goto(BASE+"/");ready()
  p.locator("#ic-feedback-preview").scroll_into_view_if_needed()
  p.evaluate("document.activeElement.blur()")
  selected=p.locator(".fb-tab[aria-selected=true]").get_attribute("data-fb-role")
  before=p.locator("#ic-feedback-preview").bounding_box()
  p.wait_for_timeout(7200)
  after=p.locator("#ic-feedback-preview").bounding_box()
  new=p.locator(".fb-tab[aria-selected=true]").get_attribute("data-fb-role")
  assert selected!=new,(selected,new)
  assert abs(before["height"]-after["height"])<=2,(before,after)
  p.locator(".fb-tab[data-fb-role=support]").click()
  assert p.locator("#ic-preview-toggle").inner_text()=="Play preview"
  p.wait_for_timeout(6900)
  assert p.locator(".fb-tab[aria-selected=true]").get_attribute("data-fb-role")=="support"
  p.screenshot(path=str(OUT/"home-preview-398.png"))
  p.emulate_media(reduced_motion="reduce")
  expect(p.locator("#ic-preview-toggle")).to_be_hidden(timeout=3000)
  print("PASS: 22 responsive layouts, both slow mobile refreshes no desktop nav flash, stable role rotation, manual pause and reduced motion. Browser errors:",errors,flush=True)
  assert not errors
  b.close()
