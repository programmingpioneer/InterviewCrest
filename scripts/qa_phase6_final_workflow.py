"""Phase 6 local browser acceptance: isolated staging application, synthetic mail/media.
No credentials or provider calls. Mobile profiles are emulation, not physical devices.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from unittest.mock import patch
import os
import secrets
import tempfile

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect
from sqlalchemy import create_engine
from app.db.models import Base, Category, GuestInterview
from app.db.session import build_session_factory
from app.modules.auth.mail_worker import drain_one
from app.modules.interviews import guest
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.staging_product import build_staging_product
from tests.test_phase2_voice_routes import FakeVoice
from scripts.qa_otp_resend import Mailer

BASE = "https://testserver"
INIT = """
Object.defineProperty(window,'SpeechRecognition',{value:undefined,configurable:true});
Object.defineProperty(window,'webkitSpeechRecognition',{value:undefined,configurable:true});
const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
navigator.mediaDevices.getUserMedia=async function(constraints){
  if(constraints.audio&&!constraints.video){
    const ac=new AudioContext();await ac.resume();
    const osc=ac.createOscillator(),gain=ac.createGain(),dest=ac.createMediaStreamDestination();
    gain.gain.setValueAtTime(0,ac.currentTime);gain.gain.setValueAtTime(.22,ac.currentTime+.3);
    gain.gain.setValueAtTime(0,ac.currentTime+1.5);
    osc.connect(gain);gain.connect(dest);osc.start();osc.stop(ac.currentTime+2);
    const track=dest.stream.getAudioTracks()[0],stop=track.stop.bind(track);
    track.stop=()=>{stop();ac.close().catch(()=>{});};return dest.stream;
  }return original(constraints);
};
try{
localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));
sessionStorage.setItem('ic:guided-tour-dismissed:v1','1');
}catch{}
"""
PROFILES = (("desktop",1440,900,False),("android-emulated",390,844,True),("iphone-emulated",430,932,True))

def flow(browser, label, width, height, mobile, output):
    email = label+"-fixture@example.com"
    password = secrets.token_urlsafe(28) + "Aa1!"
    with TemporaryDirectory(prefix="ic-phase6-") as temp:
        engine = create_engine("sqlite:///" + (Path(temp)/"qa.sqlite").as_posix())
        try:
            Base.metadata.create_all(engine)
            factory = build_session_factory(engine)
            with factory.begin() as db:
                db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
            mailer, provider, secret = Mailer(), FakeVoice(), secrets.token_bytes(32)
            app = build_staging_product(factory,secret,BASE,mailer,[email],google_provider=object(),guest_agents=None)
            app.state.cloud_voice_provider = provider
            with TestClient(app,base_url=BASE) as client, TestClient(app,base_url=BASE) as outsider:
                ctx = browser.new_context(viewport={"width":width,"height":height},is_mobile=mobile,
                    has_touch=mobile,permissions=["camera","microphone"],reduced_motion="reduce")
                ctx.add_init_script(INIT)
                assets = {}
                def serve(route):
                    q=route.request
                    u=urlsplit(q.url)
                    if u.hostname!="testserver":return route.abort()
                    if u.path.startswith("/v2-static/") and q.url in assets:return route.fulfill(**assets[q.url])
                    headers=q.all_headers();headers.pop("cookie",None)
                    if u.path=="/api/v1/auth/verification-delivery":drain_one(factory,secret,mailer)
                    res=client.request(q.method,u.path+("?" +u.query if u.query else ""),headers=headers,
                        content=q.post_data_buffer,follow_redirects=False)
                    data=dict(status=res.status_code,headers={k:v for k,v in res.headers.items()
                        if k not in {"content-length","content-encoding","transfer-encoding","set-cookie"}},body=res.content)
                    if u.path.startswith("/v2-static/") and res.status_code==200:assets[q.url]=data
                    route.fulfill(**data)
                ctx.route("**/*",serve)
                page=ctx.new_page();page.set_default_timeout(18000)
                errors=[];page.on("pageerror",lambda e:errors.append(type(e).__name__))
                def shot(name):
                    page.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot')")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),name
                    page.screenshot(path=str(output/f"{label}-{name}.png"))
                def login():
                    page.locator("#connected-login [name=email]").fill(email)
                    page.locator("#connected-login [name=password]").fill(password)
                    page.locator("#connected-login button[type=submit]").click()
                    page.wait_for_url(BASE+"/")
                try:
                    assert not client.get("/api/v1/voice/capabilities").json()["enabled"]
                    page.goto(BASE+"/register");shot("signup")
                    page.locator("#connected-register [name=name]").fill("Synthetic Candidate")
                    page.locator("#connected-register [name=email]").fill(email)
                    page.locator("#connected-register [name=password]").fill(password)
                    page.locator("#agree-terms").check()
                    page.locator("#connected-register button[type=submit]").click()
                    page.wait_for_url(BASE+"/verify-email")
                    drain_one(factory,secret,mailer)
                    assert len(mailer.sent)==1
                    page.locator("#otp-1").fill(mailer.sent[-1][2])
                    page.locator("#verify-submit-btn").click()
                    page.wait_for_url(BASE+"/login");login()
                    assert client.get("/api/v1/voice/capabilities").json()["enabled"]
                    print(label,"PASS signup, OTP verification, login and hosted authorization",flush=True)
                    page.goto(BASE+"/guest/setup")
                    expect(page.locator("#ic-speech-readiness")).to_contain_text("Cloud transcription ready")
                    page.locator("#guest-role-search").fill("Data Analyst")
                    page.get_by_role("option",name="Data Analyst",exact=True).click()
                    page.locator('[data-quick-min="1 min"]').click()
                    page.locator("#voice-picker-trigger").click()
                    page.locator("#voice-picker-list [data-voice-value='cloud:austin']").click()
                    page.locator("#btn-preview-voice").click()
                    expect(page.locator("#voice-preview-status")).to_contain_text("Sample finished")
                    page.locator("#mic-toggle").click()
                    expect(page.locator("#mic-toggle")).to_have_attribute("data-tested","true")
                    page.locator("#camera-toggle").click()
                    expect(page.locator("#camera-toggle")).to_have_attribute("aria-pressed","true")
                    expect(page.locator("#enter-room-btn")).to_have_attribute("aria-disabled","false")
                    shot("configure");page.locator("#enter-room-btn").click()
                    page.wait_for_url("**/guest/studio/*")
                    sid=page.url.rsplit("/",1)[-1]
                    page.locator("#call-start").click()
                    expect(page.locator("#cloud-voice-consent")).to_be_visible()
                    page.locator("#cloud-consent-accept").click()
                    expect(page.locator("#guest-progress")).to_have_js_property("value",1,timeout=35000)
                    shot("room")
                    # Let the full three-turn drill finish naturally.
                    page.wait_for_url("**/guest/score/"+sid,timeout=60000)
                    with factory() as db:
                        state=guest.state_of(db.get(GuestInterview,sid))
                        assert state["finished"]
                        assert len(state["answers"])==3 and all(a.get("text") for a in state["answers"])
                        assert state["answers"][0]["speech_source"]=="hosted_stt"
                    assert provider.stt_calls==3 and provider.tts_calls>=4
                    shot("quick-score")
                    claim=page.locator("#guest-claim")
                    if claim.count():claim.click()
                    else:page.locator(f'a[href="/guest/report/{sid}"]:visible').first.click()
                    page.wait_for_url("**/guest/report/"+sid)
                    expect(page.locator("[data-report-question]")).to_have_count(3)
                    shot("full-report")
                    for category in ("breakdown","agents","stress","expression","confidence",
                                     "accuracy","articles","history","analytics","questions","goals"):
                        tab=page.locator("#category-"+category)
                        if not tab.is_visible():
                            page.locator("#report-sections-toggle").click()
                        tab.click()
                        expect(page.locator("#panel-"+category)).to_be_visible()
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        if category=="questions":
                            expect(page.locator("[data-report-question]").first).to_contain_text("I verified the artifact condition.")
                    page.goto(BASE+"/guest/report/"+sid+"#goals")
                    expect(page.locator("#panel-goals")).to_be_visible()
                    expect(page.locator("[data-practice-drill]").first).to_be_visible()
                    shot("goals")
                    page.goto(BASE+"/guest/history")
                    expect(page.locator(f'a[href="/guest/report/{sid}"]').first).to_be_visible()
                    shot("history")
                    assert outsider.get("/guest/report/"+sid,follow_redirects=False).status_code==404
                    assert outsider.post("/api/v1/voice/preview",headers={"Origin":BASE},json={"voice_id":"austin"}).status_code==401
                    assert not errors,errors
                    print(label,"PASS device checks, hosted consent/audio, saved answer, Quick Score, private Full Report, goals, history",flush=True)
                finally:ctx.close()
        finally:engine.dispose()

def main():
    output=Path(tempfile.gettempdir())/"ic-phase6-e2e"
    output.mkdir(exist_ok=True)
    with patch.dict(os.environ,{"IC_ENV":"test","IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""}):
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True,args=["--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream","--autoplay-policy=no-user-gesture-required"])
            try:
                for profile in PROFILES:flow(browser,*profile,output)
            finally:browser.close()
    print("PASS three complete browser flows, 21 screenshots, no external providers or real mail")

if __name__=="__main__":
    main()
