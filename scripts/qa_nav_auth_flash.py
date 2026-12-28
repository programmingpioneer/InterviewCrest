from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:8777"
paths=["/","/features","/how-it-works","/live-interview","/articles","/help","/privacy","/terms","/cookies","/contact","/about","/interview/permissions","/interview/devices",*["/articles/"+s for s in ("star","conflict","caching","bottlenecks","encapsulation","common-mistakes","clear-wording","improve-your-answer")],"/login","/register","/verify-email","/forgot-password","/reset-password","/guest/setup"]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True)
 p=b.new_page(viewport={"width":1366,"height":768})
 errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
 held=[]
 p.route("**/api/v1/auth/navbar",lambda r:held.append(r))
 nav=p.locator("[data-shared-navbar]")
 guestlinks=nav.locator('[data-ic-session-link]:visible,[data-shared-nav-link][href="/guest/setup"]:visible')
 avatars=nav.locator("[data-account-toggle]:visible")
 pending=nav.locator("[data-account-checking]:visible")
 retry=nav.locator("[data-account-retry]:visible")
 def wait_request():
  for _ in range(30):
   if held:return
   p.wait_for_timeout(50)
  raise AssertionError("No navbar request")
 def verify_pending():
  expect(nav).to_have_attribute("data-account-state","pending")
  expect(guestlinks).to_have_count(0);expect(avatars).to_have_count(0);expect(pending).to_have_count(1)
 def respond(auth):
  wait_request();held.pop(0).fulfill(status=200,json={"authenticated":True,"name":"QA Candidate","email":"qa@example.com"} if auth else {"authenticated":False})
  expect(nav).to_have_attribute("data-account-state","authenticated" if auth else "guest")
  expect(pending).to_have_count(0)
  if auth:expect(avatars).to_have_text("QC");expect(guestlinks).to_have_count(0)
  else:expect(avatars).to_have_count(0);expect(guestlinks).to_have_count(2)
 checks=0
 for width in (1366,390):
  p.set_viewport_size({"width":width,"height":800})
  for path in paths:
   held.clear()
   p.goto(BASE+path,wait_until="domcontentloaded")
   wait_request();verify_pending();p.wait_for_timeout(100);verify_pending();respond(True)
   assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(path,width)
   checks+=1
  held.clear();p.reload(wait_until="domcontentloaded");wait_request();verify_pending();respond(False)
  held.clear();p.reload(wait_until="domcontentloaded");wait_request();verify_pending()
  held.pop(0).fulfill(status=503,body="Unavailable")
  expect(nav).to_have_attribute("data-account-state","unavailable");expect(guestlinks).to_have_count(0);expect(retry).to_have_count(1)
  retry.click();wait_request();verify_pending();respond(True)
  print("WIDTH",width,"PASS",len(paths),"routes + reload guest + failure/retry",flush=True)
 assert not errors,errors
 print("AUTH FLASH CHECKS",checks,"no wrong-state guest controls",flush=True)
 b.close()
