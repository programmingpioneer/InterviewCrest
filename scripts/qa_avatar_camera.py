"""Isolated browser acceptance for actual Windows TTS and a synthetic face feed.

Optional camera-fixture.y4m is a local QA video, never candidate data.
"""
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
from time import monotonic
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.integrations.studio_voice import WindowsStudioVoice
BASE="https://testserver"
OUT=Path(gettempdir())/"ic-avatar-qa"

def wait_predicate(page, expression, timeout=10):
 deadline=monotonic()+timeout
 while monotonic()<deadline:
  if page.evaluate(expression): return
  page.wait_for_timeout(150)
 raise AssertionError("Browser predicate did not become true: "+expression)

def run():
 OUT.mkdir(exist_ok=True)
 fixture=OUT/"camera-fixture.y4m"
 with TemporaryDirectory() as t:
  db=Path(t)/"avatar.sqlite"
  engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
  app=create_connected_app(db,BASE);app.state.guest_agents=None;app.state.studio_voice_provider=WindowsStudioVoice()
  with app.state.session_factory.begin() as s:
   s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
  client=TestClient(app,base_url=BASE)
  try:
   with sync_playwright() as pw:
    args=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream","--autoplay-policy=no-user-gesture-required"]
    if fixture.exists():args.append("--use-file-for-fake-video-capture="+str(fixture))
    b=pw.chromium.launch(channel="msedge",headless=True,args=args)
    ctx=b.new_context(viewport={"width":390,"height":844},permissions=["camera","microphone"],is_mobile=True,has_touch=True)
    static={};created=[];catalog_pending=[]
    def route(r):
     u=urlsplit(r.request.url)
     if u.hostname!="testserver":return r.abort()
     if u.path=="/api/v1/studio-voices" and not catalog_pending:
      catalog_pending.append(r);return
     if u.path=="/api/v1/guest-interviews" and r.request.method=="POST":created.append(1)
     if u.path.startswith("/v2-static/") and u.path in static:return r.fulfill(**static[u.path])
     res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
     payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
     if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
     r.fulfill(**payload)
    ctx.route("**/*",route)
    ctx.add_init_script("""window.SpeechRecognition=class{static async available(){return sessionStorage.getItem('qa:english')||'downloadable'}static async install(){sessionStorage.setItem('qa:english','available');return true}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;
    Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[{voiceURI:'qa:David',name:'Microsoft David',lang:'en-US',localService:true,default:true},{voiceURI:'qa:Zira',name:'Microsoft Zira',lang:'en-US',localService:true,default:false},{voiceURI:'qa:Unknown',name:'English device voice',lang:'en-US',localService:true,default:false}]});
    try{localStorage.setItem("ic:cookie-consent:v1",JSON.stringify({version:1,choice:"essential",expires:Date.now()+86400000}))}catch{}""")
    p=ctx.new_page();p.set_default_timeout(18000);errors=[];p.on("pageerror",lambda e:(errors.append(str(e)),print("PAGEERROR",e,flush=True)))
    p.goto(BASE+"/guest/setup")
    expect(p.locator("#enter-room-btn")).to_have_attribute("aria-disabled","true")
    assert not p.locator("#enter-room-btn").evaluate("b=>b.disabled"),"Incomplete Enter button must remain focusable for guidance"
    wait_predicate(p,"!!window.ICSetupReadiness&&!!window.ICNotify&&!document.documentElement.hasAttribute('data-ic-page-boot')",10)
    p.locator("#enter-room-btn").press("Enter")
    expect(p.locator(".ic-toast-error").first).to_contain_text("Complete your setup")
    assert not created
    p.locator(".ic-toast-error .ic-toast-dismiss").first.click()
    expect(p.locator("#ic-speech-card")).to_be_visible()
    expect(p.locator("#ic-speech-enable")).to_be_visible()
    expect(p.locator("#ic-speech-enable")).to_have_text("Enable voice captions")
    p.locator("#ic-speech-enable").click()
    expect(p.locator("#ic-speech-readiness")).to_contain_text("ready")
    expect(p.locator("#ic-speech-state")).to_have_text("Ready")
    expect(p.locator("#summary-speech-tile")).to_contain_text("Ready")
    expect(p.locator("#voice-select option[value='qa:Zira']")).to_have_count(1)
    expect(p.locator("#voice-picker-trigger")).to_be_visible()
    expect(p.locator("#voice-select")).to_be_hidden()
    def choose_voice(value):
     p.locator("#voice-picker-trigger").click()
     expect(p.locator("#voice-picker-list")).to_be_visible()
     p.locator(f'#voice-picker-list [data-voice-value="{value}"]').click()
     expect(p.locator("#voice-picker-list")).to_be_hidden()
     expect(p.locator("#voice-select")).to_have_value(value)
    choose_voice("qa:Zira")
    expect(p.locator("[data-interviewer-name]")).to_have_text("Zira")
    p.locator("#voice-picker-trigger").press("Space")
    expect(p.locator("#voice-picker-list")).to_be_focused()
    p.locator("#voice-picker-list").press("Escape")
    expect(p.locator("#voice-picker-trigger")).to_be_focused()
    p.locator("[data-speed='1.15x']").click()
    assert catalog_pending,"catalog request was not delayed"
    catalog_response=client.get("/api/v1/studio-voices")
    catalog_pending[0].fulfill(status=200,content_type="application/json",body=catalog_response.content)
    expect(p.locator("#voice-select option[value='studio:alex']")).to_have_count(1)
    expect(p.locator("#voice-select")).to_have_value("qa:Zira")
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity","maya")
    expect(p.locator("#speed-readout")).to_contain_text("1.15")
    choose_voice("qa:Unknown")
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity","neutral")
    p.locator("[data-speed='1.0x']").click()
    expect(p.locator("#studio-avatar-picks")).to_have_count(0)
    expect(p.locator("#voice-select optgroup[label='Male'] option[value='studio:alex']")).to_have_count(1)
    expect(p.locator("#voice-select optgroup[label='Female'] option[value='studio:maya']")).to_have_count(1)
    choose_voice("studio:alex")
    expect(p.locator("[data-interviewer-name]")).to_have_text("David")
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity","alex")
    choose_voice("studio:maya")
    expect(p.locator("#voice-select")).to_have_value("studio:maya")
    p.locator("#voice-picker-trigger").click()
    expect(p.locator("#voice-picker-list [data-voice-value='studio:maya']")).to_have_attribute("aria-selected","true")
    p.wait_for_timeout(220)
    p.screenshot(path=str(OUT/"voice-picker-390.png"))
    p.locator("#voice-picker-list").press("Escape")
    for w,h in [(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]:
     p.set_viewport_size({"width":w,"height":h})
     p.locator("#voice-picker-trigger").click()
     expect(p.locator("#voice-picker-list")).to_be_visible()
     rect=p.locator("#voice-picker-list").bounding_box()
     assert rect["x"]>=0 and rect["x"]+rect["width"]<=w+1,(w,h,rect)
     assert rect["y"]>=-1 and rect["y"]+rect["height"]<=h+1,(w,h,rect)
     assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
     p.locator("#voice-picker-list").press("Escape")
    p.set_viewport_size({"width":390,"height":844})
    p.locator(".ic-voice-settings").screenshot(path=str(OUT/"voice-settings-390.png"))
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity","maya")
    expect(p.locator("[data-interviewer-name]")).to_have_text("Zira")
    p.locator("#btn-preview-voice").click()
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-speaking","true",timeout=10000)
    expect(p.locator("#voice-preview-status")).to_contain_text("Sample finished",timeout=18000)
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-speaking","false")
    p.locator("#mic-toggle").click()
    expect(p.locator("#mic-toggle")).to_have_attribute("data-tested","true",timeout=15000)
    p.locator("#mic-toggle").click()
    assert not any("Microphone tested" in t for t in p.locator(".ic-toast-error").all_text_contents())
    p.locator("#camera-toggle").click()
    expect(p.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=16000)
    p.locator("[data-camera-look='soft']").click()
    if fixture.exists():
     wait_predicate(p,"window.ICFaceCamera?.faceState()==='centered'")
     expect(p.locator(".ic-soft-face-overlay")).to_be_visible(timeout=8000)
    assert p.locator("#camera-preview").evaluate("v=>!!v.srcObject")
    assert p.locator(".ic-self-guide").count()==0 or not p.locator(".ic-self-guide").first.is_visible()
    p.locator("#guest-role-search").fill("Software Engineer")
    p.get_by_role("option",name="Software Engineer",exact=True).click()
    expect(p.locator("#focus-options-status")).to_contain_text("tailored")
    for w,h in [(320,568),(390,844),(501,850),(768,1024),(1366,768)]:
     p.set_viewport_size({"width":w,"height":h});assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),w
    p.set_viewport_size({"width":1366,"height":768})
    p.evaluate("window.ICSetupSpeech.refresh('unavailable')")
    p.locator("[data-public-practice][href='#enter-room-btn']").click(force=True)
    expect(p.locator(".ic-toast-error").first).to_contain_text("Voice captions")
    expect(p.locator("#setup-ready-note")).to_contain_text("Voice captions")
    expect(p.locator("#ic-speech-enable")).to_be_hidden()
    expect(p.locator("#ic-speech-state")).to_have_text("Unavailable")
    expect(p.locator("#ic-speech-help")).to_be_visible()
    expect(p.locator("#ic-speech-recheck")).to_be_visible()
    expect(p.locator("#summary-speech-tile")).to_contain_text("Unavailable")
    p.set_viewport_size({"width":390,"height":844})
    p.locator("#ic-device-check-panel").screenshot(path=str(OUT/"device-check-unavailable-390.png"))
    p.locator("#ic-config-summary").screenshot(path=str(OUT/"setup-summary-unavailable-390.png"))
    p.evaluate("window.ICSetupSpeech.refresh('unsupported')")
    expect(p.locator("#ic-speech-enable")).to_be_hidden()
    expect(p.locator("#ic-speech-recheck")).to_be_hidden()
    expect(p.locator("#ic-speech-help")).to_be_visible()
    p.evaluate("window.ICSetupSpeech.refresh('unavailable')")

    assert not created
    p.locator(".ic-toast-error .ic-toast-dismiss").first.click()
    p.evaluate("window.ICSetupSpeech.refresh('available')")
    p.set_viewport_size({"width":390,"height":844})
    p.screenshot(path=str(OUT/"setup-390.png"))
    expect(p.locator("#enter-room-btn")).to_be_enabled()
    p.locator("#enter-room-btn").click()
    p.wait_for_url("**/guest/studio/*")
    assert len(created)==1
    expect(p.locator("[data-interviewer-name]")).to_have_text("Zira")
    assert p.evaluate("""JSON.parse(sessionStorage.getItem('ic:guest-audio:'+document.querySelector('#main').dataset.guest)).voice""")=="studio:maya"
    expect(p.locator("#camera-preview")).to_have_attribute("data-camera-filter","soft")
    # Owner screenshot: short desktop must never clip the bottom call controls.
    p.set_viewport_size({"width":1366,"height":598})
    p.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    p.wait_for_timeout(200)
    assert p.locator(".ic-call-dock").evaluate("e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight+1}"),"call dock clipped at actual desktop viewport"
    assert p.locator(".ic-call-dock").evaluate("e=>getComputedStyle(e).justifyContent")== "center","call controls are not centered"
    p.screenshot(path=str(OUT/"live-desktop-short-centered.png"))
    # Verify the Stitch-based stage and supporting panel geometry before starting.
    for w,h in [(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(1024,768),(1280,1024),(1366,768),(1440,900),(1920,1080),(844,390)]:
     p.set_viewport_size({"width":w,"height":h})
     p.evaluate("window.scrollTo({top:0,behavior:'instant'})")
     p.wait_for_timeout(120)
     stage=p.locator('section[aria-label="Live voice and camera call stage"]').bounding_box()
     side=p.locator('.ic-room-secondary').bounding_box()
     assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),f"overflow at {w}"
     if w>=1024:
      assert side["x"]>=stage["x"]+stage["width"]-1 and abs(side["y"]-stage["y"])<4,f"reference sidebar not aligned at {w}"
     else:
      assert side["y"]>stage["y"],f"mobile reading order at {w}"
     assert p.locator("#call-start").is_visible()
     dock=p.locator(".ic-call-dock").bounding_box()
     camera=p.locator("#room-cam-frame").bounding_box()
     if p.locator(".ic-call-dock").evaluate("e=>e.classList.contains('ic-dock-pinned')"):
      assert dock["y"]>=0 and dock["y"]+dock["height"]<=h+1,f"pinned dock clipped {w}"
      assert abs(dock["x"]+dock["width"]/2-w/2)<=2,f"pinned dock not centered {w}"
     else:
      assert dock["y"]>=camera["y"]+camera["height"]-1,f"in-flow controls obscure self-view at {w}"
     assert p.locator("#call-start").bounding_box()["height"]>=44
     if w in (390,398,1280,844):
      p.screenshot(path=str(OUT/f"live-reference-{w}x{h}.png"),full_page=True)
    p.set_viewport_size({"width":390,"height":844})
    expect(p.locator("#read-question")).to_be_hidden()
    p.evaluate("window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})")
    expect(p.locator(".ic-call-dock")).to_have_class(__import__("re").compile("ic-dock-pinned"))
    assert p.locator(".ic-call-dock").evaluate("e=>{const r=e.getBoundingClientRect();return r.bottom<=innerHeight+1&&r.top>=0}")
    assert p.locator(".ic-call-dock #retry-camera").count()==1
    assert p.locator(".ic-call-dock #retry-mic").count()==1
    p.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    p.wait_for_timeout(200)
    assert p.locator(".ic-call-dock").evaluate("e=>{const r=e.getBoundingClientRect();return r.bottom<=innerHeight+1&&r.top>=0}")
    assert p.locator("header nav [aria-current=step] .ic-step-full").is_visible(),"active mobile step text hidden"
    assert p.locator(".ic-focus-pill").bounding_box()["y"]>p.locator("#question-text").bounding_box()["y"],"focus overlaps active turn"
    assert p.locator("#caption-question").is_hidden(),"current question is duplicated in captions"
    assert p.locator("#ic-glance-camera").is_visible(),"collapsed camera readiness must be visible"
    assert p.locator("#ic-transcript-progress").get_attribute("value")=="0"
    p.locator("#delivery-signals summary").click()
    expect(p.locator("#signal-pace")).to_be_visible()
    p.locator("#delivery-signals summary").press("Enter")
    expect(p.locator("#signal-pace")).to_be_hidden()
    p.locator("#cc-toggle").click()
    expect(p.locator("#captions-hidden-msg")).to_be_visible()
    p.locator("#cc-toggle").click()
    expect(p.locator("#captions-bar")).to_be_visible()
    p.evaluate("document.querySelector('#camera-preview').srcObject.getVideoTracks()[0].dispatchEvent(new Event('ended'))")
    expect(p.locator("#retry-camera")).to_be_visible()
    p.locator("#retry-camera").click()
    expect(p.locator("#retry-camera")).to_be_hidden(timeout=15000)
    p.evaluate("sessionStorage.setItem('qa:english','downloadable')")
    p.locator("#call-start").click()
    expect(p.locator(".call-stage")).to_have_attribute("data-speaking","true",timeout=18000)
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-speaking","true")
    # Actual audio clock must change pose while speaking, then reset on completion.
    pose=p.locator("[data-mouth]").get_attribute("d")
    for _ in range(8):
     p.wait_for_timeout(100)
     if p.locator("[data-mouth]").get_attribute("d")!=pose:break
    else:raise AssertionError("Mouth pose did not change")
    p.screenshot(path=str(OUT/"live-speaking-390.png"))
    expect(p.locator(".call-stage")).to_have_attribute("data-listening","true",timeout=30000)
    expect(p.locator("[data-interviewer-avatar]")).to_have_attribute("data-speaking","false")
    p.evaluate("window.rec.onerror({error:'not-allowed'})")
    expect(p.locator("#retry-mic")).to_be_visible()
    p.locator("#retry-mic").click()
    expect(p.locator(".call-stage")).to_have_attribute("data-listening","true",timeout=15000)
    for w,h in [(320,568),(390,844),(501,850),(768,1024),(1366,768)]:
     p.set_viewport_size({"width":w,"height":h});assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),w
    p.screenshot(path=str(OUT/"live-desktop.png"))
    p.evaluate("""window.rec.onresult({results:[{isFinal:true,0:{transcript:'I validate the input before changing persisted data and reject negative quantities.'}}]})""")
    expect(p.locator("#send-turn")).to_be_enabled(timeout=8000)
    p.locator("#send-turn").click()
    wait_predicate(p,"document.querySelector('#guest-progress').value===1",15)
    expect(p.locator("#ic-transcript-progress")).to_have_attribute("value","1")
    expect(p.locator("#ic-transcript-empty")).to_be_hidden()
    p.locator("#header-end-btn").click();p.locator("#guest-finish").click()
    p.wait_for_url("**/guest/score/*",timeout=20000)
    assert not errors,errors
    b.close()
    print("Avatar QA PASS: studio voice preview, matching identity, real timed mouth poses, camera filter persistence, 33 layouts, voice picker, voice identity, listening, closing and score.",flush=True)
  finally:client.close();app.state.engine.dispose()
if __name__=="__main__":run()
