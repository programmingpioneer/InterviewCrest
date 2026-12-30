"""Verify opt-in classifier with synthetic mic via actual HTTPS application."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.qa_avatar3d_product import run_server
from sqlalchemy import create_engine
from app.db.models import Base
from playwright.sync_api import sync_playwright,expect
import os
speech=(Path(os.environ["TEMP"])/"ic-avatar3d-pilot/web/prompt.wav").read_bytes()
with TemporaryDirectory(ignore_cleanup_errors=True) as t:
 db=Path(t)/"fixture.sqlite";engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
 with run_server(db,speech) as base,sync_playwright() as pw:
  b=pw.chromium.launch(channel="msedge",headless=True,args=["--ignore-certificate-errors","--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream","--autoplay-policy=no-user-gesture-required"])
  c=b.new_context(ignore_https_errors=True,permissions=["microphone"],viewport={"width":390,"height":844})
  external=[];assets=[];errors=[]
  def route(r):
   if not r.request.url.startswith((base+"/","data:","blob:"+base)):external.append("external");return r.abort()
   path=urlsplit(r.request.url).path
   if "/mediapipe-audio-" in path:assets.append(path)
   r.continue_()
  c.route("**/*",route)
  c.add_init_script("Object.defineProperty(navigator,'deviceMemory',{get:()=>8});Object.defineProperty(navigator,'hardwareConcurrency',{get:()=>8});try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}")
  page=c.new_page();page.on("pageerror",lambda e:errors.append(type(e).__name__))
  page.goto(base+"/guest/setup")
  expect(page.locator("#noise-check")).to_be_disabled()
  assert not assets
  page.locator("#mic-toggle").click()
  expect(page.locator("#mic-toggle")).to_have_attribute("aria-pressed","true",timeout=15000)
  assert not assets
  page.locator("#noise-check").click()
  try:expect(page.locator("#noise-status")).to_have_attribute("data-noise-phase","complete",timeout=22000)
  except Exception:
   print(json.dumps({"phase":page.locator("#noise-status").get_attribute("data-noise-phase"),"status":page.locator("#noise-status").inner_text(),"asset_count":len(assets),"browser_errors":errors}),flush=True);raise
  assert len(assets)>=4
  result=page.locator("#noise-status").inner_text()
  assert result.startswith(("No obvious","Background noise detected","Speech detected","Sound check uncertain"))
  page.locator("#mic-toggle").click()
  expect(page.locator("#noise-check")).to_be_disabled()
  assert not external and not errors
  print(json.dumps({"actual_https":True,"lazy_load":True,"mic_permission":True,"completed":True,"result":result,"external_requests":len(external),"browser_errors":len(errors)}),flush=True)
  b.close()
