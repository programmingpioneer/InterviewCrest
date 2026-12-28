"""Browser test of compact, dismissible synthetic notifications."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os
OUT=Path(os.environ["TEMP"])/"ic-mobile-compact"
OUT.mkdir(exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True)
 p=b.new_page(viewport={"width":320,"height":568})
 p.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}""")
 for w,h in [(320,568),(390,844),(430,932),(844,390),(1366,768)]:
  p.set_viewport_size({"width":w,"height":h});p.goto("http://localhost:8777/")
  expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=7000)
  p.wait_for_function("!!window.ICNotify");p.wait_for_timeout(700)
  p.evaluate("w=>ICNotify.success('Changes saved','Your preferences have been updated. '+w)",w)
  toast=p.locator(".ic-toast")
  expect(toast).to_have_count(1);p.wait_for_timeout(320)
  r=toast.bounding_box()
  assert r["x"]>=0 and r["x"]+r["width"]<=w+1
  if w<=550:
   assert r["height"]<=78 and r["width"]<=304,(w,r)
   p.evaluate("w=>ICNotify.error('Action unsuccessful','Check your connection, then try again. '+w)",w)
   expect(toast).to_have_count(1)
   expect(toast).to_have_class(__import__("re").compile("ic-toast-error"))
  p.wait_for_timeout(320)
  if w==390:p.screenshot(path=str(OUT/"toast-390.png"))
  toast.locator(".ic-toast-dismiss").click()
  if w<=550:expect(toast).to_have_count(0)
 print("PASS 5 notification viewport checks; compact/mobile single toast and dismiss")
 b.close()
