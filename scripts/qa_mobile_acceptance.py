"""Final local browser acceptance. Synthetic accounts, fake devices, scripted speech.
Never target port 8777 or real data. Run with isolated QA server on 8776."""
from scripts.qa_guest_devices import complete_device_checks

from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit
import os,sqlite3,json,sys
from playwright.sync_api import sync_playwright,expect
from PIL import Image
from app.modules.interviews.guest import score_for
BASE="http://localhost:8776";H={"Origin":BASE}
OUT=Path.home()/"Downloads"/"InterviewCrest-Mobile-E2E-2026-12-27";OUT.mkdir(exist_ok=True)
SIZES=[(320,568),(360,800),(390,844),(398,650),(430,932),(768,1024),(1024,768),(1280,800),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600),(683,384)]
PUBLIC=["/","/features","/role-tracks","/feedback","/how-it-works","/articles","/help","/about","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices"]+["/articles/"+s for s in ("star","conflict","caching","bottlenecks","encapsulation","common-mistakes","clear-wording","improve-your-answer")]
RESULT={"layouts":0,"states":[],"failures":[],"browser_errors":[],"routes":[],"flows":[],"link_checks":0}
flows_only="--flows-only" in sys.argv
if flows_only:
    baseline=json.loads((OUT/"PUBLIC_BASELINE.json").read_text(encoding="utf8"))
    assert baseline["layouts"]==378 and not baseline["failures"] and not baseline["browser_errors"] and baseline["link_checks"]>=60
    RESULT.update({k:baseline[k] for k in RESULT})
def record(name):
 RESULT["flows"].append(name);print("PASS",name,flush=True)
def save():
 (OUT/"FINAL_E2E_RESULTS.json").write_text(json.dumps(RESULT,indent=2),encoding="utf8")
def state(sid):
 db=Path((Path(os.environ["TEMP"])/"ic-final-qa-db.txt").read_text().strip()).resolve()
 assert db.name=="guest.sqlite" and db.parent.name.startswith("ic-guest-") and db.parent.parent==Path(os.environ["TEMP"]).resolve()
 with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as c:
  row=c.execute("select state from guest_interviews where id=?",(sid,)).fetchone()
  return json.loads(row[0])
FAKE="""window.SpeechRecognition=class{static async available(){return 'available'}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[{lang:'en-US',localService:true,name:'mock',voiceURI:'mock'}]});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};window.qaUtterances=[];speechSynthesis.speak=u=>{window.qaUtterances.push(u.text);u.onstart?.();setTimeout(()=>u.onend?.(),70)};"""
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="msedge",headless=True,args=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
  c=b.new_context(viewport={"width":390,"height":844},permissions=["camera","microphone"])
  c.add_init_script(FAKE)
  p=c.new_page();p.set_default_timeout(12000)
  anon=b.new_context(viewport={"width":390,"height":844});q=anon.new_page()
  for page in (p,q):
   page.on("pageerror",lambda e:RESULT["browser_errors"].append(str(e)[:180]))
   page.on("response",lambda r:RESULT["browser_errors"].append(f"{r.status} {urlsplit(r.url).path}") if r.status>=400 and "/v2-static/" in r.url else None)
  def ready(page=p):
   page.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot')",timeout=6000)
   expect(page.locator(".ic-content-skeleton")).to_have_count(0,timeout=5000);page.evaluate("document.fonts.ready")
  def layout(name,page=p,sizes=SIZES,shot=False):
   for w,h in sizes:
    page.set_viewport_size({"width":w,"height":h});page.wait_for_timeout(55)
    data=page.evaluate("""()=>({width:document.documentElement.scrollWidth,controls:[...document.querySelectorAll('main :is(a,button,input,select,textarea),header :is(a,button),dialog :is(a,button,input)')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility==='visible'&&e.type!=='hidden'&&!e.closest('[aria-hidden=true]')).filter(e=>{let r=e.getBoundingClientRect();const sc=e.closest("#report-category-tabs");if(sc&&sc.scrollWidth>sc.clientWidth+1&&["auto","scroll"].includes(getComputedStyle(sc).overflowX))return false;return r.width>0&&(r.left<-1||r.right>innerWidth+1)}).map(e=>e.id||e.textContent.trim().slice(0,45)).slice(0,6)})""")
    if data["width"]>w+1 or data["controls"]:RESULT["failures"].append([name,w,h,data])
    if w==398 or (shot and w in (390,1366)):
     page.evaluate("window.scrollTo({top:0,behavior:'instant'})");page.wait_for_timeout(70);page.screenshot(path=OUT/f"{name.replace('/','-').strip('-') or 'home'}-{w}.png")
     if w==398 and name.startswith("report-"):
      panel=page.locator("#panel-"+name[7:]);panel.scroll_into_view_if_needed();page.screenshot(path=OUT/f"{name}-content-{w}.png")
     if w==398:
      page.evaluate("window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})");page.wait_for_timeout(45)
      end=page.evaluate("document.scrollingElement.scrollHeight-innerHeight-scrollY")
      if end>3:RESULT["failures"].append(["unreachable scroll bottom",name,w,end])
      page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    RESULT["layouts"]+=1
   RESULT["states"].append({"state":name,"widths":len(sizes)})
   page.set_viewport_size({"width":390,"height":844})
  links=set()
  def visit(route,name=None,code=200,shot=False,page=p):
   r=page.goto(BASE+route,wait_until="domcontentloaded");assert r.status==code,(route,r.status);ready(page)
   layout(name or route,page,shot=shot);RESULT["routes"].append(route)
   if route in PUBLIC:
    expect(page.locator("header[data-shared-navbar]")).to_have_count(1)
    expect(page.locator("header[data-shared-navbar] [data-public-practice]")).to_have_count(1)
    for href in page.locator("a[href]").evaluate_all("els=>els.map(e=>e.href)"):
     parsed=urlsplit(href)
     if parsed.scheme=="http" and parsed.netloc=="localhost:8776" and not parsed.path.startswith("/v2-static/"):links.add(parsed.path+("?" +parsed.query if parsed.query else ""))
   print("Layout",name or route,flush=True)
  def api(path,data,expected=200,ctx=c):
   r=ctx.request.post(BASE+path,headers=H,data=data);assert r.status==expected,(path,r.status,r.text()[:150]);return r.json()
  def setup(role,duration,article=None):
   if article:
    p.goto(BASE+"/articles/"+article);ready();p.locator(f'a[href="/guest/setup?article={article}"]:visible').first.click();p.wait_for_url("**/guest/setup?article="+article)
   else:
    p.goto(BASE+"/guest/setup");ready()
    s=p.locator("#guest-role-search");s.fill(role);p.get_by_role("option",name=role,exact=True).click();expect(s).to_have_value(role)
   ready()
   if duration==900:p.locator("#mode-full-card").click()
   else:p.locator(f'[data-quick-min="{duration//60} min"]').click()
   expect(p.locator(f'input[name=duration_seconds][value="{duration}"]')).to_be_checked()
   expect(p.locator("#focus-options-status")).to_contain_text("tailored")
   if not article:p.locator('[data-track="role-core"]').click()
   expect(p.locator(".focus-chip[aria-pressed=true]")).to_have_count(1)
   assert p.locator('input[name=article]').input_value()==(article or "")
  def live_turns(label,expected,texts,device_controls=False):
   cam=p.locator("#camera-toggle");cam.click();expect(cam).to_have_attribute("aria-pressed","true",timeout=15000)
   complete_device_checks(p)
   p.locator("#enter-room-btn").click();p.wait_for_url("**/guest/studio/*");ready()
   sid=p.url.rsplit("/",1)[-1];expect(p.locator("#guest-progress")).to_have_attribute("max",str(expected));layout(label+"-room",shot=label=="drill")
   p.locator("#call-start").click();p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=18000)
   if device_controls:
    clock=p.locator("#timer").text_content();p.wait_for_timeout(1250);expect(p.locator("#timer")).to_have_text(clock)
    assert p.locator("#guest-progress").evaluate("e=>e.value")==0
    p.locator("#mute").click();expect(p.locator("#mute")).to_have_attribute("aria-pressed","true");p.locator("#mute").click();p.locator('.call-stage[data-listening=true]').wait_for(timeout=15000)
    expect(p.locator("#camera-preview")).to_be_visible()
    expect(p.locator("button#camera-toggle")).to_have_count(0)
    assert p.locator("#camera-preview").evaluate("e=>e.srcObject.getVideoTracks().some(t=>t.readyState==='live')")
    p.locator("#cc-toggle").click();expect(p.locator("#cc-toggle")).to_have_attribute("aria-pressed","false");p.locator("#cc-toggle").click()
    p.locator("#header-end-btn").click();expect(p.locator("#end-modal")).to_be_visible();p.locator("#resume-interview-btn").click();expect(p.locator("#end-modal")).to_be_hidden()
   for i,text in enumerate(texts):
    p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=20000)
    expect(p.locator("#question-count")).to_contain_text(f"{i+1} of {expected}")
    if expected==14:
     if i in (1,3,5,7,9):expect(p.locator("#question-source")).to_have_text("Follow-up question")
     if i>=12:expect(p.locator("#question-source")).to_have_text("Closing question")
    p.evaluate("window.rec.onspeechstart?.()");expect(p.locator("#turn-clock-label")).to_have_text("Answer time remaining",timeout=6000)
    p.evaluate("""t=>{window.rec.onspeechend?.();window.rec.onresult({resultIndex:0,results:[Object.assign([{transcript:t}],{isFinal:true})]})}""",text)
    if i==0:
     expect(p.locator("#send-turn")).to_be_enabled(timeout=2500);p.locator("#send-turn").click()
    if i<expected-1:expect(p.locator("#question-count")).to_contain_text(f"{i+2} of {expected}",timeout=18000)
    else:p.wait_for_url("**/guest/score/"+sid,timeout=25000)
    if i%4==0 or i==expected-1:print("Voice",label,i+1,"/",expected,flush=True)
   ready();s=state(sid);assert s["finished"] and [a["text"] for a in s["answers"]]==texts,(label,len(s["answers"]))
   assert all(a.get("capture")=="voice" for a in s["answers"])
   RESULT.setdefault("scores",[]).append({"mode":label,"answered":len(texts),"reference_score":score_for(s)["value"],"assessed":sum(a.get("coverage") is not None for a in s["answers"])})
   layout(label+"-score",shot=label=="drill")
   for graph in ("bar","radar","line"):
    p.locator(f'[data-graph-tab="{graph}"]').click();expect(p.locator("#graph-view-"+graph)).to_be_visible()
   record(label+" voice interview, actual saves, graph controls")
   return sid
  def claim(sid):
   if "/guest/report/" not in p.url:
    btn=p.locator("#guest-claim")
    if btn.count():btn.click()
    else:p.locator(f'a[href="/guest/report/{sid}"]:visible').first.click()
   p.wait_for_url("**/guest/report/"+sid);ready()
  if not flows_only:
   # Public matrix and actual article entry actions.
   for route in PUBLIC:visit(route,shot=route in ("/","/articles","/articles/star","/help"))
   for route in ("/login","/register","/forgot-password","/reset-password"):visit(route,shot=route in ("/login","/register"))
   visit("/missing-final-qa","404",404)
   for link in sorted(links):
    r=c.request.get(BASE+link,timeout=8000);RESULT["link_checks"]+=1
    if r.status>=400:RESULT["failures"].append(["public link",link,r.status])
   record("22 public destinations, 4 auth screens, 404 and internal links")
   for slug in ("star","conflict","caching","bottlenecks","encapsulation","common-mistakes","clear-wording","improve-your-answer"):
    p.goto(BASE+"/articles/"+slug);ready();p.locator(f'a[href="/guest/setup?article={slug}"]:visible').first.click();p.wait_for_url("**/guest/setup?article="+slug)
    expect(p.locator('input[name=article]')).to_have_value(slug);assert p.locator("#guest-role").input_value()
   record("All 8 article Practice links preserve topic")
   (OUT/"PUBLIC_BASELINE.json").write_text(json.dumps(RESULT,indent=2),encoding="utf8")
  p.goto(BASE+"/");ready();p.locator('a[href="/guest/setup"]:visible').first.click();p.wait_for_url("**/guest/setup");ready()
  search=p.locator("#guest-role-search");search.fill("nonexistent-job-qwerty");expect(p.get_by_role("option",name="nonexistent-job-qwerty",exact=True)).to_be_visible();search.fill("Data Analyst");search.press("ArrowDown");search.press("Enter");expect(search).to_have_value("Data Analyst")
  p.locator('[data-track="behavioral-star"]').click();assert p.locator(".focus-chip[aria-pressed=true]").count()==1;p.locator('[data-track="role-core"]').click()
  p.locator('[data-quick-min="1 min"]').click();expect(p.locator('input[name=duration_seconds][value="60"]')).to_be_checked()
  p.locator("#btn-preview-voice").click();expect(p.locator("#speaker-result")).to_contain_text("Sample finished")
  p.locator("#check-speaker").click();expect(p.locator("#speaker-result")).to_contain_text("Sample finished")
  m=p.locator("#mic-toggle");m.click();expect(m).to_have_attribute("aria-pressed","true",timeout=12000);m.click();expect(m).to_have_attribute("aria-pressed","false")
  cam=p.locator("#camera-toggle");cam.click();expect(cam).to_have_attribute("aria-pressed","true",timeout=12000);cam.click();expect(cam).to_have_attribute("aria-pressed","true")
  assert p.locator("#camera-preview").evaluate("e=>e.srcObject.getVideoTracks().some(t=>t.readyState===\'live\')")
  layout("configure",shot=True);record("Home CTA, search, single focus, durations, fake mic/speaker/camera")
  texts=["COUNT(*) counts all rows. COUNT(score) counts only non-null scores. Zero is non-null.","I would use a left join from candidates and count the interview ID; unmatched candidates have a count of zero.","I would investigate why scores are missing, keep the original nulls and compare different assumptions."]
  sid=live_turns("drill",3,texts,True)
  raw=p.content();assert all(t not in raw for t in texts),"Guest preview exposed full answer"
  assert anon.request.get(BASE+"/guest/report/"+sid,max_redirects=0).status in (403,404)
  p.locator(f'a[href="/register?view=guest-report&id={sid}"]:visible').first.click()
  p.wait_for_url("**/register?view=guest-report&id="+sid);ready()
  email="endtoend-qa-"+uuid4().hex[:10]+"@example.com";password=uuid4().hex+"Aa1!QaSynthetic"
  f=p.locator("#connected-register");f.locator("[name=name]").fill("Final E2E QA");f.locator("[name=email]").fill(email);f.locator("[name=password]").fill(password);f.locator("#agree-terms").check();f.locator("button[type=submit]").click()
  p.wait_for_url("**/verify-email*");ready();layout("otp-issued",shot=False)
  expect(p.locator("#panel-otp")).to_be_visible();p.locator("#connected-verify button[type=submit]").click();p.wait_for_url("**/login*")
  f=p.locator("#connected-login");f.locator("[name=email]").fill(email);f.locator("[name=password]").fill(password);f.locator("button[type=submit]").click();p.wait_for_url("**/guest/report/"+sid);ready()
  expect(p.locator("[data-report-question]")).to_have_count(3);record("Signup, issued local OTP, sign-in, same-session report; guest transcript privacy")
  # Full report tabs and exact saved answers.
  for tab in "analytics breakdown agents stress expression confidence accuracy questions goals articles history".split():
   p.locator("#report-mobile-select").select_option(tab) if p.locator("#report-mobile-select").is_visible() else p.locator("#category-"+tab).click();expect(p.locator("#panel-"+tab)).to_be_visible();ready();layout("report-"+tab,shot=tab in ("analytics","questions"))
  p.locator("#report-mobile-select").select_option("questions") if p.locator("#report-mobile-select").is_visible() else p.locator("#category-questions").click();ready()
  first=p.locator("[data-report-question]").first
  if first.locator("summary").count() and first.get_attribute("open") is None:first.locator("summary").click()
  expect(first).to_contain_text(texts[0]);record("11 Full Report categories and transcript evidence")
  # Real signed-in 5 and 15 minute modes, plus a separate public article track.
  setup("Data Analyst",300)
  quick=texts+["I would compare the result with source records, check nulls and document assumptions.","I like pizza.","I would test on a small sample, check edge cases and explain the method."]
  qid=live_turns("quick",6,quick);claim(qid);expect(p.locator("[data-report-question]")).to_have_count(6)
  setup("Frontend Developer",900)
  full=["I build accessible interfaces using semantic HTML, readable labels and keyboard navigation.","I verify keyboard order, focus and accessible names with a browser test.","I compare network waterfalls and performance traces, then measure before and after.","I would isolate the bottleneck before changing any component.","I use responsive layouts, minmax grids and flexible images.","I check overflow at narrow and wide viewport sizes.","I choose a small reusable component with clear props and error states.","I would test loading, error and empty states before release.","I would isolate a failing interaction and write a reproducible test.","I compare alternatives and verify the result with accessibility and performance checks.","I handle input validation at the server as well as in the UI.","I document evidence and use a small pull request for review.","I want to improve my explanation of trade-offs.","I will practise with a real user and review the feedback."]
  fid=live_turns("full",14,full);claim(fid);expect(p.locator("[data-report-question]")).to_have_count(14)
  setup("Software Engineer",60,"caching")
  aid=live_turns("article",3,["A cache stampede happens when many requests miss an expired cache and hit the origin together.","Use request coalescing or locking, and stagger refresh times with jitter.","Measure origin load, cache hit ratio and latency before and after."]);claim(aid)
  assert state(aid)["article"]=="caching";record("1/5/15-minute and article interviews saved in the same account")
  # History and progress, partial navigation.
  visit("/guest/history","history",shot=True)
  expect(p.locator("[data-history-row]")).to_have_count(4)
  for mode,n in (("drill",2),("quick",1),("full",1),("all",4)):
   p.locator(f'[data-filter="{mode}"]').click();expect(p.locator("[data-history-row]:visible")).to_have_count(n)
  p.locator("#account-history-search").fill("no-matching-sessions");expect(p.locator("#account-history-empty")).to_be_visible();p.locator("#account-history-search").fill("")
  assert p.locator(f'a[href="/guest/score/{sid}?preview=1"]').count()==1
  expect(p.locator('.ic-mobile-bottom a[href="/my-progress"]')).to_have_count(0);visit("/my-progress","progress",shot=True)
  for own in (sid,qid,fid,aid):assert p.locator(f'a[href="/guest/report/{own}"]').count()>0
  record("History 1/5/15 search filters, same report links, old Progress route retained without navbar link")
  p.goto(BASE+"/articles/star");ready();expect(p.locator("#helpful-count")).to_have_text("0");p.locator("#helpful-guide").click();expect(p.locator("#helpful-count")).to_have_text("1");p.reload();ready();expect(p.locator("#helpful-count")).to_have_text("1");p.locator("#helpful-guide").click();expect(p.locator("#helpful-count")).to_have_text("0")
  record("Article helpful persisted and synced without navigation")
  p.goto(BASE+"/contact");ready();p.locator("#contact-name").fill("Synthetic mobile QA");p.locator("#contact-email").fill(email);p.locator("#contact-topic").select_option("device");p.locator("#contact-message").fill("Synthetic support request from isolated browser QA.");p.locator("#contact-send").click();expect(p.locator("#contact-success-text")).to_contain_text("Request saved (IC-")
  record("Legal sections and persisted support request")

  # Profile settings and private/public sharing.
  visit("/profile","profile",shot=True)
  handle="final.qa."+uuid4().hex[:6];p.locator("#pf-username").fill(handle);p.locator("#pf-headline").fill("Backend & data practice");p.locator("#pf-bio").fill("Synthetic portfolio acceptance test.");p.locator("#pf-role").select_option(label="Data Analyst");p.locator("#account-profile-form button[type=submit]").click();expect(p.locator("#profile-save-status")).to_contain_text("Saved.")
  image=OUT/"synthetic-avatar.png";Image.new("RGB",(64,64),"#006a61").save(image);p.locator("#profile-image-avatar").set_input_files(str(image));expect(p.locator("[data-avatar-slot] img")).to_have_count(2)
  p.locator('[data-mode-duration="300"]').click();expect(p.locator("#duration-save-status")).to_contain_text("Default format saved")
  p.reload();ready();expect(p.locator("#pf-username")).to_have_value(handle)
  visit("/settings","settings")
  visit("/profile/public-preview","private-profile");expect(p.locator("header[data-shared-navbar]")).to_have_count(1)
  url=BASE+"/u/"+handle;assert anon.request.get(url).status==404
  p.goto(BASE+"/profile");ready();p.locator("#manage-sharing").click();expect(p.locator("#visibility-private")).to_have_attribute("aria-pressed","true");expect(p.locator("#sharing-session-list input")).to_have_count(4)
  p.locator(f'#sharing-session-list input[value="{sid}"]').check()
  p.locator("#visibility-public").click();expect(p.locator("#sharing-status")).to_contain_text("Public profile saved")
  q.goto(url);ready(q);expect(q.locator(".public-highlight")).to_have_count(1);assert all(x not in q.content() for x in (email,sid,qid,fid,aid,*texts));layout("public-profile",q,shot=True)
  q.locator("#copy-share-link").click();expect(q.locator("#share-profile-modal")).to_be_visible();layout("share-dialog",q);q.keyboard.press("Escape")
  assert anon.request.get(url+"/image/avatar").status==404
  expect(p.locator("#visibility-public")).to_have_attribute("aria-pressed","true");p.locator("#visibility-private").click();expect(p.locator("#sharing-status")).to_contain_text("Profile is private");expect(p.locator("#visibility-private")).to_have_attribute("aria-pressed","true")
  assert anon.request.get(url).status==404 and anon.request.get(url+"/image/avatar").status==404
  for own in (sid,qid,fid,aid):assert anon.request.get(BASE+"/guest/report/"+own,max_redirects=0).status in (403,404)
  record("Profile save/photo/preferences, private preview, selected public share, revoke, unauthorized report denial")
  # Verify navbar snapshot, real sign out and sign in again.
  p.goto(BASE+"/");ready();expect(p.locator("[data-shared-navbar]")).to_have_attribute("data-account-state","authenticated")
  for w,h in [(320,568),(398,650),(844,390)]:
   p.set_viewport_size({"width":w,"height":h});p.locator("#ic-shared-toggle").click();panel=p.locator("#ic-shared-menu");expect(panel).to_be_visible()
   limits=panel.evaluate("e=>{let r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:innerWidth,height:innerHeight}}")
   assert limits["left"]>=0 and limits["right"]<=w+1 and limits["bottom"]<=h+1,limits
   expect(panel.get_by_role("link",name="Home",exact=True)).to_be_visible()
   p.screenshot(path=OUT/f"mobile-menu-{w}x{h}.png")
   p.keyboard.press("Escape");expect(panel).to_be_hidden();expect(p.locator("#ic-shared-toggle")).to_be_focused()
  record("Responsive mobile menu, active state, keyboard close")
  p.set_viewport_size({"width":390,"height":844})
  p.locator("[data-account-toggle]:visible").click();menu=p.locator(".ic-account-menu:visible");expect(menu.locator('[data-metric="runs"]')).to_have_text("4");layout("navbar-popover",shot=True,sizes=[(390,844)])
  menu.locator(".ic-account-signout").click();p.wait_for_url("**/login");assert c.request.get(BASE+"/api/v1/auth/navbar-summary").status==401
  f=p.locator("#connected-login");f.locator("[name=email]").fill(email);f.locator("[name=password]").fill(password);f.locator("button[type=submit]").click();p.wait_for_url(BASE+"/");ready();p.goto(BASE+"/guest/history");ready();expect(p.locator("[data-history-row]")).to_have_count(4)
  record("Navbar actual metrics, sign out, re-login retains history")
  # Recovery UI only initiates simulated email. Test invalid reset token as an owner-safe rejection.
  p.goto(BASE+"/forgot-password");ready();p.locator("#recovery-form input[name=email]").fill(email);p.locator("#recovery-form button[type=submit]").click();expect(p.locator("#recovery-status")).not_to_have_text("")
  assert c.request.post(BASE+"/api/v1/auth/reset",headers=H,data={"email":email,"token":"invalid","password":"New-QA-password-123!"}).status==400
  record("Recovery request and invalid token rejection (email simulated)")
  # Permission-denial fixture (does not request a real device).
  denied=b.new_context(viewport={"width":390,"height":844});d=denied.new_page();d.add_init_script(FAKE+"""Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:()=>Promise.reject(new DOMException('Denied','NotAllowedError'))});""")
  d.goto(BASE+"/guest/setup");ready(d);d.locator("#mic-toggle").click();expect(d.locator("#mic-toggle")).to_have_attribute("aria-pressed","false");d.locator("#camera-toggle").click();expect(d.locator("#camera-toggle")).to_have_attribute("aria-pressed","false");assert d.locator("#ic-device-help-button").get_attribute("href")=="/interview/permissions";denied.close()
  record("Microphone and camera permission denial/help")
  b.close()
 RESULT["complete"]=True
except Exception as e:
 RESULT["complete"]=False;RESULT["fatal"]=str(e)[:500];save();raise
finally:save()
print("FINAL",json.dumps({"layouts":RESULT["layouts"],"flows":len(RESULT["flows"]),"links":RESULT["link_checks"],"failures":RESULT["failures"],"browser_errors":RESULT["browser_errors"]}),flush=True)
assert not RESULT["failures"] and not RESULT["browser_errors"],RESULT["failures"][:8]
