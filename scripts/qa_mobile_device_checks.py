"""Mobile browser fixtures; no capture from real hardware."""
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:8777"
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True,args=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
    ctx=b.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True,permissions=["camera","microphone"])
    p=ctx.new_page()
    p.add_init_script("""Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[]}); const play=HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play=function(){if(this.id==='camera-preview'&&this.hidden)return Promise.reject(new DOMException('Hidden preview','NotAllowedError')); return play.call(this)};""")
    p.goto(BASE+"/guest/setup")
    speaker=p.locator("#check-speaker")
    cam=p.locator("#camera-toggle")
    expect(speaker).to_be_enabled(timeout=3000)
    speaker.click()
    expect(p.locator("#speaker-result")).to_contain_text("finished",timeout=6000)
    cam.click()
    expect(cam).to_have_attribute("aria-pressed","true",timeout=5000)
    expect(p.locator("#camera-preview")).to_be_visible()
    cam.click()
    expect(cam).to_have_attribute("aria-pressed","false")
    expect(p.locator("#camera-preview")).to_be_hidden()
    assert p.locator("#camera-preview").evaluate("v=>v.srcObject===null")
    print("PASS: speaker sound without TTS and visible mobile camera preview; stream released.",flush=True)
    b.close()
