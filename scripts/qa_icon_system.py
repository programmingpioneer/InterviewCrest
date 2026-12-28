"""Verify local original Lucide artwork in actual preview, not just markup."""
from playwright.sync_api import sync_playwright
from pathlib import Path
from xml.etree import ElementTree as ET
BASE="http://localhost:8777"
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True,chromium_sandbox=True)
 p=b.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
 p.goto(BASE+"/");p.evaluate("document.fonts.ready")
 count=p.locator("svg[data-ic-icon]").count()
 assert count>=10,"Landing has not adopted the canonical Lucide sprite"
 assert p.locator("svg[data-ic-icon='chart-column-increasing']").count()==1
 assert p.locator("svg[data-ic-icon='code-xml']").count()==1
 assert p.locator("svg[data-ic-icon='headset']").count()==1
 for r in ["/","/articles","/articles/star","/login","/register","/guest/setup","/forgot-password","/help","/privacy","/interview/devices"]:
  p.goto(BASE+r)
  p.wait_for_timeout(150)
  for w,h in [(390,844),(1440,900)]:
   p.set_viewport_size({"width":w,"height":h})
   fail=p.evaluate("""()=>[...document.querySelectorAll('svg[data-ic-icon]')].filter(e=>e.getClientRects().length && getComputedStyle(e).visibility!=='hidden').filter(e=>{let r=e.getBBox(),u=e.querySelector('use');return !u||!u.getAttribute('href').startsWith('/v2-static/ic-lucide-icons.svg')||r.width<=0||r.height<=0}).map(e=>e.dataset.icIcon)""")
   assert not fail,(r,w,fail)
  assert not p.locator('svg[data-ic-icon] use[href^="http"]').count(),r
 b.close()
print("PASS canonical local icons, 10 routes, 20 viewport icon layouts")
