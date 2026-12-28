"""Disposable Edge smoke test. Simulates speech, never accesses physical devices."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import sys,uvicorn,threading,time,io,contextlib
from scripts import launch_preview as demo
from playwright.sync_api import sync_playwright,expect
if __name__=="__main__":sys.argv=["launch_preview.py","--port","8775"]
buffer=io.StringIO()
def smoke(app,**options):
 server=uvicorn.Server(uvicorn.Config(app,**options))
 worker=threading.Thread(target=server.run,daemon=True)
 worker.start()
 try:
  for _ in range(100):
   if server.started:break
   time.sleep(.05)
  assert server.started
  password=buffer.getvalue().split("DEMO PASSWORD: ")[1].splitlines()[0]
  with sync_playwright() as driver:
   browser=driver.chromium.launch(channel="msedge",headless=True)
   page=browser.new_page()
   page.set_default_timeout(6000)
   errors=[]
   page.on("pageerror",lambda e:errors.append(str(e)))
   def check(name):
    original=page.viewport_size
    for w,h in [(320,640),(360,800),(390,844),(430,900),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]:
     page.set_viewport_size(dict(width=w,height=h))
     assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),(name,w)
     if name in ("login","register") and w in (1366,1440):
      assert page.evaluate("document.documentElement.scrollHeight<=innerHeight+1"),(name,w,"scroll")
     if w in (390,768,1440):
      page.screenshot(path=str(shots/f"{name}-{w}.png"),full_page=True)
    page.set_viewport_size(original)
    assert not errors,errors
    print("PASS",name,file=sys.stderr)
   import tempfile
   shots=Path(tempfile.mkdtemp(prefix="ic-demo-"))
   print(shots,file=sys.stderr)
   import secrets
   address="qa@example.com"
   page.set_viewport_size(dict(width=390,height=844))
   page.goto(demo.BASE+"/register")
   page.fill("#name","Test Student")
   page.fill("#email",address)
   page.fill("#password",secrets.token_urlsafe(18))
   page.click("form button[type=submit]")
   page.wait_for_url("**/verify-email")
   page.fill("#code",app.state.mailer.messages[-1][1])
   page.click("form button[type=submit]")
   page.wait_for_url("**/login")
   page.click("a[href='/forgot-password']")
   page.fill("#email",address)
   page.click("form button[type=submit]")
   expect(page.locator("#recovery-status")).to_contain_text("simulated")
   page.goto(demo.BASE+"/reset-password#token="+app.state.mailer.resets[-1][1])
   new_password=secrets.token_urlsafe(18)
   page.fill("#email",address)
   page.fill("#password",new_password)
   page.fill("#confirm",new_password)
   page.click("form button[type=submit]")
   page.wait_for_url("**/login")
   page.fill("#email",address)
   page.fill("#password",new_password)
   page.click("form button[type=submit]")
   page.wait_for_url("**/dashboard")
   page.click(".nav-mobile")
   page.click("#logout")
   page.wait_for_url("**/login")
   print("PASS register, verify, forgot, reset, sign in and sign out",file=sys.stderr)
   page.goto(demo.BASE+"/")
   expect(page.get_by_role("link",name="Start preparing",exact=True)).to_be_visible(timeout=700)
   check("home")
   for screen in ("register","forgot-password","reset-password","verify-email","login"):
    page.goto(demo.BASE+"/"+screen)
    if screen=="reset-password":expect(page.locator("#recovery-status")).to_contain_text("valid password reset link")
    elif screen=="verify-email":expect(page.locator("#verify-status")).to_contain_text("No pending verification")
    else:expect(page.locator("form button[type=submit]")).to_be_enabled()
    check(screen)
   page.fill("[name=email]",demo.EMAIL)
   page.fill("[name=password]",password)
   page.click("button[type=submit]")
   page.wait_for_url("**/dashboard")
   page.set_viewport_size(dict(width=390,height=844))
   for path in ("/dashboard", "/interview/setup", "/interview/setup?topic=software-engineering/encapsulation"):
    before_menu=[]
    def delay_menu(route):
     page.wait_for_function("document.querySelector('#main') && document.fonts.status === 'loaded'")
     before_menu.append(page.locator("#main").bounding_box()["y"])
     route.continue_()
    page.route("**/navigation.js",delay_menu)
    try:
     page.goto(demo.BASE+path,wait_until="networkidle")
     after_menu=page.locator("#main").bounding_box()["y"]
     assert len(before_menu)==1 and abs(before_menu[0]-after_menu)<=2,(path,before_menu,after_menu)
    finally:
     page.unroute("**/navigation.js",delay_menu)
   print("PASS mobile menu initialization preserves dashboard and setup positions",file=sys.stderr)
   page.goto(demo.BASE+"/dashboard")
   check("dashboard")
   expect(page.get_by_role("link",name="Start role interview",exact=True)).to_be_visible(timeout=800)
   expect(page.get_by_role("link",name="Start topic interview",exact=True)).to_be_visible(timeout=800)
   page.set_viewport_size(dict(width=390,height=844))
   page.click('.dash-paths a[href="/learning-hub"]')
   check("hub")
   page.fill("#hub-search","encapsulation")
   page.click('a[data-lesson][href$="/encapsulation"]')
   check("lesson")
   page.click('#start-topic')
   expect(page.locator("h1")).to_contain_text("Encapsulation",timeout=900)
   check("topic-setup")
   page.click("button[form=setup-form]")
   expect(page.locator("#question-text")).to_contain_text("Encapsulation")
   check("topic-room")
   for n in range(3):
    page.fill("#answer","I tested the reservation rule with two carts "+str(n))
    page.click("#answer-form button[type=submit]")
    expect(page.locator("#question-progress")).to_have_attribute("value",str(n+1))
   page.click("#review-link")
   expect(page.locator("h1")).to_contain_text("Encapsulation")
   expect(page.locator(".review-turn")).to_have_count(3)
   check("topic-report")
   topic_report=page.url
   page.goto(demo.BASE+"/dashboard")
   expect(page.locator("#history a").first).to_have_attribute("href",topic_report.removeprefix(demo.BASE))
   expect(page.locator("#history article").first).to_contain_text("Encapsulation",timeout=600)
   expect(page.locator("#history article").first).to_contain_text("Report ready",timeout=600)
   submissions=[]
   page.on("request",lambda req: submissions.append(req.url) if req.url.endswith("/answers") else None)
   page.add_init_script("""window.SpeechRecognition=class {
    static async available(){return 'available'}
    start(){if(window.playing)throw Error("Overlapping audio");window.rec=this;this.onstart()}
    stop(){this.onend()}
    abort(){}
   }; SpeechRecognition.prototype.processLocally=true;
   speechSynthesis.getVoices=()=>[{lang:'en-US',localService:true,name:'mock'}];
   window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
   speechSynthesis.speak=u=>{window.playing=true;u.onstart?.();setTimeout(()=>{window.playing=false;u.onend?.()},400)};
   navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException("Denied","NotAllowedError")};""")
   page.set_viewport_size(dict(width=1440,height=900))
   page.get_by_role("link",name="Start role interview").click()
   page.get_by_role("radio",name="Data Analyst").check(timeout=4000)
   expect(page.locator("#setup-selection")).to_contain_text("Data Analyst")
   page.click("#camera-toggle")
   expect(page.locator("#camera-status")).to_contain_text("unavailable")
   expect(page.locator("#camera-status")).to_have_class("device-problem")
   expect(page.locator(".ic-permission")).to_have_attribute("open", "")
   page.locator(".ic-permission summary").click()
   page.click("#mic-toggle")
   expect(page.locator("#device-status")).to_contain_text("denied")
   expect(page.locator(".ic-permission")).to_have_attribute("open", "")
   check("role-setup")
   page.set_viewport_size(dict(width=1440,height=900))
   page.click("button[form=setup-form]")
   expect(page.locator("#question-text")).to_contain_text("Data Analyst",timeout=2000)
   page.wait_for_selector("[data-listening=true]")
   check("room")
   expect(page.locator("#question-text")).to_contain_text("non-null")
   expect(page.get_by_role("button",name="Mute",exact=True)).to_be_visible(timeout=900)
   page.wait_for_timeout(3100)
   assert page.locator("#question-progress").evaluate("el=>el.value")==0
   for n in range(3):
    page.wait_for_selector("[data-listening=true]")
    page.evaluate("""rec.onspeechstart();rec.onresult({results:[{isFinal:true,0:{transcript:'I checked missing values before reporting the result.'}}]});rec.onspeechend()""")
    if n==0:
     page.wait_for_timeout(1600)
     page.evaluate("rec.onspeechstart()")
     page.wait_for_timeout(1600)
     assert page.locator("#question-progress").evaluate("el=>el.value")==0
     page.evaluate("rec.onspeechend()")
    expect(page.locator("#question-progress")).to_have_attribute("value",str(n+1))
   page.click("#review-link")
   expect(page.locator("h1")).to_contain_text("Data Analyst")
   expect(page.locator(".review-turn")).to_have_count(3)
   assert len(submissions)==3,submissions
   check("role-report")
   role_report=page.url
   page.goto(demo.BASE+"/dashboard")
   expect(page.locator("#history a").first).to_have_attribute("href",role_report.removeprefix(demo.BASE))
   page.locator("#history a").first.click()
   expect(page.locator("h1")).to_contain_text("Data Analyst")
   page.goto(demo.BASE+"/interview/results/2")
   expect(page.locator("#report-source")).to_contain_text("Sample report")
   page.set_viewport_size(dict(width=390,height=844))
   page.goto(demo.BASE+"/learning-hub/software-engineering/transactions")
   page.click("#start-topic")
   page.click("button[form=setup-form]")
   for i in range(3):
    page.wait_for_selector("[data-listening=true]")
    page.evaluate("""rec.onspeechstart();rec.onresult({results:[{isFinal:true,0:{transcript:'I would roll back the reservation.'}}]});rec.onspeechend()""")
    expect(page.locator("#question-progress")).to_have_attribute("value",str(i+1))
   page.click("#review-link")
   expect(page.locator("h1")).to_contain_text("Transactions")
   assert len(submissions)==6,submissions
   assert not errors,errors
   print("PASS mobile topic voice, desktop role voice, exactly six submissions",file=sys.stderr)
   browser.close()
 finally:
  server.should_exit=True
  worker.join(5)
if __name__=="__main__":
 from unittest.mock import patch
 with patch.object(uvicorn,"run",smoke),contextlib.redirect_stdout(buffer):demo.main()
