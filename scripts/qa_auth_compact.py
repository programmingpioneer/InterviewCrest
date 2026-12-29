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
 app.state.google_provider=object()  # UI fixture only; no provider route requested.
 with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
 client=TestClient(app,base_url=BASE);static={};slow=[False];trial=[False]
 def route(r):
  u=urlsplit(r.request.url)
  if u.hostname!="testserver" or r.request.method!="GET":return r.abort()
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
  ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
  p=ctx.new_page();errors=[];findings=[];p.on("pageerror",lambda e:errors.append(type(e).__name__))
  def ready():
   expect(p.locator("html[data-ic-page-boot],.ic-content-skeleton")).to_have_count(0,timeout=6000)
   p.evaluate("document.fonts.ready")
  for path in ("/login","/register","/verify-email","/forgot-password","/reset-password"):
   if path=="/verify-email":
    p.evaluate("""sessionStorage.setItem('ic_verification',JSON.stringify({email:'qa@example.com',challenge_id:'0'.repeat(64),expiresAt:Date.now()+600000}))""")
   p.goto(BASE+path);ready()
   if path=="/verify-email":expect(p.locator("#panel-otp")).to_be_visible()
   if path in ("/login","/register"):
    expect(p.locator(".ic-google-consent")).to_be_visible()
    assert p.locator(".ic-google-option").bounding_box()["y"]<p.locator("main form").bounding_box()["y"]
   for w,h in SIZES:
    p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(50)
    m=p.evaluate("""()=>{let d=document.documentElement,r=e=>e?.getBoundingClientRect();let s=document.querySelector('main section[aria-labelledby]'),f=document.querySelector('main form'),submit=f?.querySelector('button[type=submit]');return {wide:d.scrollWidth,high:d.scrollHeight,header:Math.round(r(document.querySelector('header')).height),card:Math.round(r(s)?.height||0),submit:Math.round(r(submit)?.bottom||0),aside:Math.round(r(document.querySelector('main aside'))?.height||0),footer:Math.round(r(document.querySelector('footer'))?.height||0)}}""")
    print(path,w,h,m,flush=True)
    if m["wide"]>w+1:findings.append((path,w,h,"overflow",m))
    if (w,h) in [(360,740),(390,844),(1366,768),(768,1024)] and m["high"]>h+2:findings.append((path,w,h,"ordinary screen scroll",m))
    if (w,h) in [(390,844),(1366,768)]:
     p.screenshot(path=str(OUT/(path[1:]+f"-{w}.png")))
   p.set_viewport_size({"width":683,"height":384})  # 200% desktop layout reflow equivalent, not physical browser zoom.
   assert p.evaluate("document.documentElement.scrollWidth")<=684
   p.set_viewport_size({"width":320,"height":568});p.evaluate("scrollTo(0,0)")
   submit=p.locator("main form button[type=submit]").first
   if submit.count() and submit.is_visible():
    submit.scroll_into_view_if_needed();assert submit.is_visible()
  p.goto(BASE+"/register");ready()
  p.set_viewport_size({"width":320,"height":400})
  p.locator("#connected-register button[type=submit]").click()
  expect(p.locator("#name-error")).to_be_visible()
  assert p.evaluate("document.documentElement.scrollWidth")<=321
  p.locator("#connected-register button[type=submit]").scroll_into_view_if_needed()
  print("Findings",findings, "errors",errors,flush=True)
  assert not findings and not errors
  b.close()
