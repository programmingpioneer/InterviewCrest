"""Mobile acceptance: sign-in, menu, focus choices, readable device controls."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os
BASE="http://localhost:8777"
OUT=Path(os.environ["TEMP"])/"ic-mobile-compact"
OUT.mkdir(exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True)
 ctx=b.new_context(viewport={"width":320,"height":568},is_mobile=True,has_touch=True)
 ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}""")
 p=ctx.new_page()
 def ready():
  expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=7000)
  p.evaluate("document.fonts.ready")
 for w,h in [(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(844,390)]:
  p.set_viewport_size({"width":w,"height":h})
  p.goto(BASE+"/");ready()
  header=p.locator("header[data-shared-navbar]")
  expect(header).to_have_attribute("data-account-state","guest")
  signin=header.locator(".ic-exact-account-actions [data-ic-session-link]")
  expect(signin).to_be_visible(timeout=2000)
  assert signin.bounding_box()["height"]>=40
  header.locator("#ic-shared-toggle").click()
  panel=header.locator("#ic-shared-menu")
  expect(panel).to_be_visible()
  assert panel.locator(".ic-mobile-menu-chevron").count()>=6
  assert panel.bounding_box()["width"]<=min(w-18,310)+1
  p.keyboard.press("Escape");expect(panel).to_be_hidden()
  p.goto(BASE+"/guest/setup");ready()
  p.locator("#guest-role-search").fill("Software Engineer")
  p.get_by_role("option",name="Software Engineer",exact=True).click()
  expect(p.locator("#focus-options-status")).to_contain_text("tailored")
  chips=p.locator(".focus-chip")
  assert chips.count()>=3 and all("SQL" not in text for text in chips.all_text_contents())
  if w<=550:
   r1=chips.nth(0).bounding_box();r2=chips.nth(1).bounding_box()
   assert abs(r1["y"]-r2["y"])<=2 and r2["x"]>r1["x"], "Focus needs two compact columns"
   assert r1["height"]>=44
   mic=p.locator("#mic-select");speaker=p.locator("#speaker-select")
   assert mic.bounding_box()["width"]>=200 and speaker.bounding_box()["width"]>=200
   assert p.locator("#mic-toggle").bounding_box()["height"]>=40
  p.locator('[data-track="system-tradeoffs"]').click()
  assert p.locator(".focus-chip[aria-pressed=true]").count()==1
  assert p.locator("#selected-focus-tracks").input_value()=="system-tradeoffs"
  assert "System & Trade-off Depth" in p.locator("#summary-focus-list").inner_text()
  assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),w
  if w in (320,390):
   p.locator(".focus-chip").first.scroll_into_view_if_needed()
   p.screenshot(path=str(OUT/f"focus-{w}.png"))
   p.locator("#mic-select").scroll_into_view_if_needed()
   p.screenshot(path=str(OUT/f"devices-{w}.png"))
   p.goto(BASE+"/");ready();p.screenshot(path=str(OUT/f"home-{w}.png"))
   header.locator("#ic-shared-toggle").click()
   p.wait_for_timeout(300)
   p.screenshot(path=str(OUT/f"menu-{w}.png"))
 print("PASS seven phone/tablet/landscape states; navigation, focus, device controls")
 b.close()
