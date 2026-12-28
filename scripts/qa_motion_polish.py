"""Browser acceptance for motion-only layer. Run against disposable 8776 only."""
from playwright.sync_api import sync_playwright, expect
from pathlib import Path
BASE="http://localhost:8776"
OUT=Path.home()/"Downloads"/"InterviewCrest-Motion-Polish-2026-12-27";OUT.mkdir(exist_ok=True)
SIZES=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600),(398,650)]
error=[];states=0
with sync_playwright() as pw:
 browser=pw.chromium.launch(channel="msedge",headless=True)
 context=browser.new_context(viewport={"width":1366,"height":768})
 page=context.new_page()
 page.on("pageerror",lambda e:error.append(str(e)))
 page.on("response",lambda r:error.append(f"{r.status}: {r.url}") if r.status>=400 and "/v2-static/" in r.url else None)
 def ready(p):
  p.wait_for_function("()=>!document.documentElement.hasAttribute('data-ic-page-boot')")
  expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=5000)
  p.evaluate("document.fonts.ready")
 def matrix(name,p=page):
  global states
  for w,h in SIZES:
   p.set_viewport_size({"width":w,"height":h});p.wait_for_timeout(80)
   assert p.evaluate("document.documentElement.scrollWidth")<=w+1,(name,w,h)
   assert p.evaluate("""()=>[...document.querySelectorAll('.ic-selection-marker:not([hidden])')].every(e=>{let r=e.getBoundingClientRect(),p=e.parentElement.getBoundingClientRect();return r.left>=p.left-2&&r.right<=p.right+2})"""),(name,w,h,"marker")
   if w in (390,1366):
    p.evaluate("()=>window.scrollTo(0,0)");p.wait_for_timeout(150);p.screenshot(path=OUT/f"{name}-{w}.png")
   states+=1
 page.goto(BASE+"/",wait_until="domcontentloaded");ready(page)
 grid=page.locator("#studio .ic-motion-grid")
 expect(grid).to_have_count(1,timeout=3000);expect(grid).to_have_attribute("aria-hidden","true")
 expect(grid).to_have_attribute("data-motion-grid-active","true")
 expect(page.locator("nav[aria-label='Primary navigation'] .ic-selection-marker")).to_have_count(1)
 assert grid.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
 page.locator("#capabilities").scroll_into_view_if_needed()
 expect(page.locator("#capabilities")).to_have_attribute("data-ic-motion-revealed","true",timeout=4000)
 expect(grid).to_have_attribute("data-motion-grid-active","false",timeout=4000)
 page.set_viewport_size({"width":1366,"height":768});page.evaluate("()=>window.scrollTo(0,0)")
 expect(grid).to_have_attribute("data-motion-grid-active","true",timeout=4000)
 matrix("home")
 for route,name in [("/features","features"),("/role-tracks","roles"),("/feedback","feedback"),("/articles","articles"),("/login","sign-in"),("/register","sign-up")]:
  page.goto(BASE+route,wait_until="domcontentloaded");ready(page);matrix(name)
  assert page.locator(".ic-motion-grid").count()==0
 page.goto(BASE+"/guest/setup");ready(page);page.set_viewport_size({"width":1366,"height":768})
 p=page.locator("#mode-full-card");before=p.bounding_box();p.click();expect(p).to_have_attribute("aria-pressed","true");after=p.bounding_box()
 assert abs(before["width"]-after["width"])<1 and abs(before["height"]-after["height"])<1,(before,after)
 assert "inset" in p.evaluate("e=>getComputedStyle(e).boxShadow")
 page.locator("#guest-role-search").fill("Software Engineer");page.get_by_role("option",name="Software Engineer",exact=True).click();expect(page.locator("#focus-options-status")).to_contain_text("tailored");page.locator('[data-track="role-core"]').click();expect(page.locator('[data-track="role-core"]')).to_have_attribute("aria-pressed","true")
 assert page.locator(".focus-chip[aria-pressed=true]").count()==1
 matrix("configure")
 page.set_viewport_size({"width":390,"height":844})
 p.scroll_into_view_if_needed();p.screenshot(path=OUT/"mode-selection-mobile.png")
 assert not error,error
 reduced=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
 p=reduced.new_page();p.goto(BASE+"/");ready(p)
 assert p.locator(".ic-motion-grid i").first.evaluate("e=>getComputedStyle(e).animationName")=="none"
 p.locator("#capabilities").scroll_into_view_if_needed();p.wait_for_timeout(400)
 assert p.locator("#capabilities").get_attribute("data-ic-motion-revealed") is None
 assert p.locator("#capabilities").evaluate("e=>getComputedStyle(e).opacity")=="1"
 matrix("reduced-home",p)
 browser.close()
print(f"MOTION PASS: {states} responsive states, active markers, one-time scroll reveal, grid pause, reduced-motion, stable selected geometry, zero browser errors")
