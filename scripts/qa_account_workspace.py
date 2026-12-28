"""Local disposable preview browser QA, creates only synthetic @example.com account."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
from uuid import uuid4
import json
BASE="http://localhost:8777";HEADERS={"Origin":BASE}
sizes=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]
out=Path.home()/"Downloads"/"InterviewCrest-Account-Workspace-2026-12-25";out.mkdir(exist_ok=True)
email="account-qa-"+uuid4().hex[:9]+"@example.com";password=uuid4().hex+"Aa1!QaSynthetic";newpass="New-"+uuid4().hex+"!"
errors=[];checks=0
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True)
 ctx=b.new_context(viewport={"width":1440,"height":900},reduced_motion="reduce")
 p=ctx.new_page();p.on("pageerror",lambda e:errors.append(str(e)[:180]))
 p.on("response",lambda r:errors.append(f"{r.status} {r.url.split('?')[0]}") if r.status>=400 and "/v2-static/" in r.url else None)
 def api(route,data=None):
  r=ctx.request.get(BASE+route,headers=HEADERS) if data is None else ctx.request.post(BASE+route,headers=HEADERS,data=data)
  assert r.ok,(route,r.status,r.text()[:120]);return r.json()
 def layout(name):
  global checks
  for w,h in sizes:
   p.set_viewport_size({"width":w,"height":h});p.evaluate("document.fonts.ready");p.evaluate("scrollTo(0,0)")
   bad=p.evaluate("""()=>{const controls=[...document.querySelectorAll('main a,main button,main input,main select,[data-shared-navbar] button,[data-shared-navbar] a')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&e.type!=='hidden');return {overflow:document.documentElement.scrollWidth-innerWidth,clipped:controls.filter(e=>{const r=e.getBoundingClientRect();return r.left<-2||r.right>innerWidth+2}).map(e=>e.id||e.textContent.trim().slice(0,50))}}""")
   assert bad["overflow"]<=1 and not bad["clipped"],(name,w,h,bad)
   if w in (390,1440):p.screenshot(path=out/f"{name}-{w}.png",full_page=True,animations="disabled")
   checks+=1
  p.set_viewport_size({"width":1440,"height":900})
 def avatar():return p.locator("[data-account-toggle]:visible").first
 p.goto(BASE+"/");expect(p.locator('[data-ic-session-link]:visible').first).to_be_visible()
 assert api("/api/v1/auth/navbar")=={"authenticated":False}
 p.goto(BASE+"/register")
 f=p.locator("#connected-register");f.locator('[name=name]').fill("Account QA");f.locator('[name=email]').fill(email);f.locator('[name=password]').fill(password);f.locator("#agree-terms").check();f.locator('button[type=submit]').click()
 p.wait_for_url("**/verify-email");p.locator("#connected-verify button[type=submit]").click();p.wait_for_url("**/login")
 f=p.locator("#connected-login");f.locator('input[type=email]').fill(email);f.locator('input[type=password]').fill(password);f.locator('button[type=submit]').click();p.wait_for_url("**/guest/history")
 expect(avatar()).to_have_text("AQ")
 avatar().focus();avatar().press("ArrowDown");expect(p.locator(".ic-account-menu:visible a").first).to_be_focused()
 p.keyboard.press("Escape");expect(avatar()).to_be_focused();expect(avatar()).to_have_attribute("aria-expanded","false")
 avatar().click();expect(p.locator(".ic-account-menu:visible [data-account-email]")).to_have_text(email)
 gap=p.locator(".ic-account-menu:visible nav").evaluate("el=>parseFloat(getComputedStyle(el).rowGap)")
 assert gap<=8,("Excessive desktop account menu spacing",gap)
 for w,h in [(1440,900),(390,844),(320,568)]:
  p.set_viewport_size({"width":w,"height":h});v=avatar();expect(v).to_be_visible()
  if v.get_attribute("aria-expanded")!="true":v.click()
  m=p.locator(".ic-account-menu:visible");expect(m).to_be_visible();rect=m.bounding_box();assert rect["x"]>=0 and rect["x"]+rect["width"]<=w+1,(w,rect)
  p.screenshot(path=out/f"avatar-menu-{w}.png")
 p.locator(".ic-account-menu:visible a[href='/profile']").click();p.wait_for_url("**/profile")
 p.locator("#profile-name").fill("Sana QA Candidate")
 p.locator("#profile-role").select_option(label="Data Analyst");role_id=int(p.locator("#profile-role").input_value())
 p.locator("#profile-level").select_option("entry");p.locator("#account-profile-form button[type=submit]").click()
 expect(p.locator("#profile-save-status")).to_contain_text("Profile saved")
 expect(avatar()).to_have_text("SQ")
 p.reload();expect(p.locator("#profile-name")).to_have_value("Sana QA Candidate");expect(p.locator("#profile-role")).to_have_value(str(role_id))
 layout("profile")
 p.goto(BASE+"/guest/setup");expect(p.locator("#guest-role")).to_have_value(str(role_id));expect(p.locator('input[name=level][value=entry]')).to_be_checked()
 answers=["COUNT(*) counts every completed row. COUNT(score) counts only non-null scores. COUNT(score) ignores unevaluated interviews.",
          "Use a LEFT JOIN from candidates to interviews. The right side interview ID is NULL for unmatched candidates. COUNT(interview.id) counts matching IDs.",
          "Check why scores are missing. Keep the observed scores and compare assumptions before calculating the mean."]
 sessions=[]
 for i in range(2):
  p.goto(BASE+"/guest/setup")
  create=api("/api/v1/guest-interviews",{"attempt":str(uuid4()),"role":role_id,"level":"entry","focus":"balanced","article":"","live":False,"duration_seconds":60})
  sid=create["url"].rsplit("/",1)[-1];endpoint="/api/v1/guest-interviews/"+sid
  api(endpoint+"/begin",{})
  for j,text in enumerate(answers):api(endpoint+"/answer",{"index":j,"text":text,"capture":"voice"})
  claim=api(endpoint+"/claim",{});sessions.append(sid);assert claim["url"]=="/guest/report/"+sid
 p.goto(BASE+"/guest/history")
 rows=p.locator("[data-history-row]:visible");expect(rows).to_have_count(2)
 p.locator("#account-history-search").fill("not-a-real-role");expect(rows).to_have_count(0);expect(p.locator("#account-history-empty")).to_be_visible()
 p.locator("#account-history-search").fill("Data Analyst");expect(rows).to_have_count(2)
 p.locator("#account-history-duration").select_option("300");expect(rows).to_have_count(0)
 p.locator("#account-history-duration").select_option("60");expect(rows).to_have_count(2)
 p.get_by_role("button",name="Clear filters").click();expect(p.locator("#account-history-search")).to_have_value("");expect(p.locator("#account-history-duration")).to_have_value("");expect(rows).to_have_count(2)
 layout("history")
 p.evaluate("window.qaHeader=document.querySelector('[data-shared-navbar]')")
 p.locator('.ic-account-tabs a[href="/my-progress"]').click();p.wait_for_url("**/my-progress");p.locator("html[data-ic-loading]").wait_for(state="detached")
 expect(p.locator("#account-trend progress")).to_have_count(2)
 assert p.evaluate("window.qaHeader===document.querySelector('[data-shared-navbar]')")
 expect(p.locator("#account-trend")).to_contain_text("Data Analyst")
 layout("progress")
 p.locator(f'a[href="/guest/report/{sessions[-1]}"]').first.click();p.wait_for_url("**/guest/report/"+sessions[-1]);expect(p.locator("[data-report-question]")).to_have_count(3)
 expect(p.locator('a[href="/my-progress"]:visible').last).to_be_visible()
 layout("full-report")
 p.goto(BASE+"/settings");p.get_by_role("button",name="Show passwords").click();expect(p.locator("#current-password")).to_have_attribute("type","text");p.get_by_role("button",name="Hide passwords").click();expect(p.locator("#current-password")).to_have_attribute("type","password");layout("settings")
 p.locator("#account-rate").select_option("1.15");p.locator("#account-audio-form button").click();expect(p.locator("#audio-save-status")).to_contain_text("saved")
 p.goto(BASE+"/guest/setup");expect(p.locator("#guest-detail")).to_contain_text("1.15x")
 p.goto(BASE+"/settings")
 p.locator("#current-password").fill(password);p.locator("#new-password").fill(newpass);p.locator("#confirm-password").fill(newpass)
 p.locator("#account-password-form button[type=submit]").click();p.wait_for_url("**/login")
 assert api("/api/v1/auth/navbar")=={"authenticated":False}
 f=p.locator("#connected-login");f.locator('input[type=email]').fill(email);f.locator('input[type=password]').fill(newpass);f.locator('button[type=submit]').click();p.wait_for_url("**/guest/history")
 expect(avatar()).to_have_text("SQ");avatar().click();p.locator(".ic-account-menu:visible").get_by_role("button",name="Sign Out").click();p.wait_for_url("**/login")
 assert api("/api/v1/auth/navbar")=={"authenticated":False}
 assert not errors,errors
 print("PASS account avatar desktop/mobile/keyboard; persisted profile; saved setup defaults; history search/duration; comparable 2-point trend; report; voice preference; password rotation and dropdown logout;",checks,"layouts",flush=True)
 (out/"browser-summary.json").write_text(json.dumps({"layouts":checks,"errors":errors,"synthetic_reports":len(sessions)},indent=2))
 b.close()
