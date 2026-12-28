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
   page.goto(demo.BASE+"/my-progress")
   page.fill("[name=email]",demo.EMAIL)
   page.fill("[name=password]",password)
   page.click("button[type=submit]")
   page.wait_for_url("**/dashboard")
   print("login passed",file=sys.stderr)
   errors=[]
   page.on("pageerror",lambda e:errors.append(str(e)))
   page.add_init_script("""window.SpeechRecognition=class {
    static async available(){return 'available'}
    start(){window.rec=this;this.onstart()}
    stop(){this.onend()}
    abort(){}
   }; SpeechRecognition.prototype.processLocally=true;
   speechSynthesis.getVoices=()=>[{lang:'en-US',localService:true,name:'mock'}];
   window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
   speechSynthesis.speak=u=>{u.onstart?.();setTimeout(()=>u.onend(),50)};""")
   # Reproduce a browser with the previous form-scoped setup script cached.
   page.route("**/connected-setup.js",lambda r:r.fulfill(
       body=r.fetch().text().replace('document.querySelector("button[form=setup-form]")','setup.querySelector("button[type=submit]")'),
       content_type="application/javascript"))
   page.goto(demo.BASE+"/interview/setup")
   page.get_by_role("radio",name="General HR").check()
   expect(page.locator("#setup-selection")).to_contain_text("General HR")
   expect(page.locator("button[form=setup-form]")).to_be_enabled()
   def layout():
    for w in (320,360,390,430,768,1024,1366,1440,1920,844,1024):
     page.set_viewport_size(dict(width=w,height=390 if w==844 else 768 if w==1024 else max(w+80,844)))
     assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),(page.url,w)
   layout()
   assert page.locator("#mode").input_value()=="handsfree"
   page.click("#check-speaker")
   page.click("button[form=setup-form]")
   page.wait_for_url("**/interview/room/*")
   assert not errors,errors
   page.wait_for_selector('[data-listening=true]')
   layout()
   page.evaluate("""rec.onresult({results:[{isFinal:true,0:{transcript:'I helped my team finish the project on time.'}}]})""")
   page.wait_for_timeout(1600)
   page.evaluate("rec.onspeechstart()")
   page.wait_for_timeout(1700)
   assert page.locator("#question-progress").evaluate("el=>el.value")==0
   page.evaluate("rec.onspeechend()")
   page.wait_for_function("document.querySelector('#question-progress').value===1")
   page.wait_for_selector('[data-listening=true]')
   page.get_by_role("button",name="Mute",exact=True).click(timeout=1000)
   expect(page.locator("#answer")).to_be_editable()
   page.get_by_role("button",name="Unmute",exact=True).click()
   page.wait_for_selector("[data-listening=true]")
   page.evaluate("""rec.onresult({results:[{isFinal:true,0:{transcript:"A second confirmed response."}}]})""")
   page.get_by_role("button",name="Submit now",exact=True).click()
   expect(page.locator("#question-progress")).to_have_attribute("value","2",timeout=1500)
   page.wait_for_timeout(3200)
   expect(page.locator("#question-progress")).to_have_attribute("value","2")
   page.click("#call-start")
   assert not errors,errors
   print("PASS handsfree 22 layouts, silence reset and next question",file=sys.stderr)
   browser.close()
 finally:
  server.should_exit=True
  worker.join(5)
if __name__=="__main__":
 from unittest.mock import patch
 with patch.object(uvicorn,"run",smoke),contextlib.redirect_stdout(buffer):demo.main()
