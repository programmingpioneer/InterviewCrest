"""Final Fast Interview V2 acceptance on disposable staging composition.
Chromium desktop/Android/iPhone viewport and touch profiles; not physical phones or Safari.
Mail, review, hosted TTS/STT and candidate devices are synthetic. No external requests.
"""
import argparse
from contextlib import closing
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory, gettempdir
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect
from sqlalchemy import create_engine
from app.db.models import Base, Category, GuestInterview
from app.db.session import build_session_factory
from app.modules.auth.mail_worker import drain_one
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.modules.interviews import guest
from app.integrations.guest_agents import LocalAgents
from app.staging_product import build_staging_product
from scripts.qa_otp_resend import Mailer
from tests.test_phase2_voice_routes import FakeVoice

BASE="https://testserver"
PROFILES={"desktop":(1440,900,False),"android":(390,844,True),"iphone":(393,852,True)}

class ReviewFixture(LocalAgents):
    def __init__(self):
        super().__init__("fixture")
        self.calls=[]

    async def improve_turn(self,state,index):
        self.calls.append((index,state["finished"]))
        text=state["answers"][index]["text"]
        state["answers"][index]["clarity"]={"evidence":text,"feedback":"Explain how you verified the result."}
        return True


def run(browser,profile):
    width,height,mobile=PROFILES[profile]
    email=f"fast-v2-{profile}@example.com"
    password=secrets.token_urlsafe(24)+"Aa1!"
    with TemporaryDirectory(prefix="ic-fast-v2-final-",ignore_cleanup_errors=True) as folder:
        engine=create_engine("sqlite:///"+(Path(folder)/"fixture.sqlite").as_posix());Base.metadata.create_all(engine)
        factory=build_session_factory(engine)
        with factory.begin() as db:db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        mailer=Mailer();secret=secrets.token_bytes(32);reviews=ReviewFixture();voice=FakeVoice()
        app=build_staging_product(factory,secret,BASE,mailer,[email],google_provider=object(),guest_agents=reviews)
        app.state.cloud_voice_provider=voice
        try:
            with TestClient(app,base_url=BASE) as client, closing(TestClient(app,base_url=BASE)) as outsider:
                context=browser.new_context(viewport={"width":width,"height":height},is_mobile=mobile,has_touch=mobile,permissions=["camera","microphone"],reduced_motion="reduce")
                context.add_init_script("""Object.defineProperty(window,'SpeechRecognition',{value:undefined,configurable:true});Object.defineProperty(window,'webkitSpeechRecognition',{value:undefined,configurable:true});
                const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
                navigator.mediaDevices.getUserMedia=async function(constraints){if(constraints.audio&&!constraints.video){const ac=new AudioContext();await ac.resume();const osc=ac.createOscillator(),gain=ac.createGain(),dest=ac.createMediaStreamDestination();gain.gain.setValueAtTime(0,ac.currentTime);gain.gain.setValueAtTime(.22,ac.currentTime+.3);gain.gain.setValueAtTime(0,ac.currentTime+1.5);osc.connect(gain);gain.connect(dest);osc.start();osc.stop(ac.currentTime+2);const track=dest.stream.getAudioTracks()[0],stop=track.stop.bind(track);track.stop=()=>{stop();ac.close().catch(()=>{});};return dest.stream;}return original(constraints);};
                try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
                assets={};external=[];errors=[];calls=[]
                def serve(r):
                    q=r.request;u=urlsplit(q.url)
                    if u.hostname!="testserver":external.append("blocked");return r.abort()
                    if u.path.startswith('/v2-static/') and q.url in assets:return r.fulfill(**assets[q.url])
                    if u.path=="/api/v1/auth/verification-delivery":drain_one(factory,secret,mailer)
                    if q.method=="POST":calls.append(u.path)
                    response=client.request(q.method,u.path+("?"+u.query if u.query else ""),headers={k:v for k,v in q.headers.items() if k!="cookie"},content=q.post_data_buffer,follow_redirects=False)
                    payload=dict(status=response.status_code,headers={k:v for k,v in response.headers.items() if k not in {"content-length","content-encoding","transfer-encoding","set-cookie"}},body=response.content)
                    if u.path.startswith('/v2-static/') and response.status_code==200:assets[q.url]=payload
                    r.fulfill(**payload)
                context.route("**/*",serve)
                p=context.new_page();p.set_default_timeout(20000);p.on("pageerror",lambda e:errors.append(type(e).__name__))
                def layout():
                    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(profile,"horizontal overflow")
                # Guests have no hosted voice access before verified login.
                assert outsider.get('/api/v1/voice/capabilities').json()['enabled'] is False
                p.goto(BASE+"/register");p.locator('input[name=name]').fill('Synthetic Candidate');p.locator('input[name=email]').fill(email);p.locator('input[name=password]').fill(password);p.locator('#agree-terms').check();layout()
                p.locator('#connected-register button[type=submit]').click();p.wait_for_url('**/verify-email*')
                drain_one(factory,secret,mailer)
                otp=next(v for purpose,recipient,v in reversed(mailer.sent) if recipient==email)
                p.locator('#otp-1').fill(otp);p.locator('#verify-submit-btn').click();p.wait_for_url('**/login*');layout()
                p.locator('#connected-login input[name=email]').fill(email);p.locator('#connected-login input[name=password]').fill(password);p.locator('#connected-login button[type=submit]').click();p.wait_for_url(BASE+'/');assert client.get('/api/v1/voice/capabilities').json()['enabled'] is True
                print(profile,'verified signup and login',flush=True)
                p.goto(BASE+'/guest/setup');expect(p.locator('#ic-speech-readiness')).to_contain_text('Cloud transcription ready')
                p.locator('#guest-role-search').fill('Data Analyst');p.get_by_role('option',name='Data Analyst',exact=True).click();expect(p.locator('#focus-options-status')).to_contain_text('tailored')
                p.locator('[data-quick-min="1 min"]').click();p.locator('#voice-picker-trigger').click();p.locator("#voice-picker-list [data-voice-value='cloud:austin']").click()
                p.locator('#btn-preview-voice').click();expect(p.locator('#voice-preview-status')).to_contain_text('Sample finished',timeout=15000)
                p.locator('#mic-toggle').click();expect(p.locator('#mic-toggle')).to_have_attribute('data-tested','true',timeout=16000)
                p.locator('#camera-toggle').click();expect(p.locator('#camera-toggle')).to_have_attribute('aria-pressed','true',timeout=16000)
                expect(p.locator('#enter-room-btn')).to_have_attribute('aria-disabled','false');layout()
                p.locator('#enter-room-btn').click();p.wait_for_url('**/guest/studio/*');sid=p.url.rsplit('/',1)[-1];api='/api/v1/guest-interviews/'+sid
                assert client.get(api).json()['plan_status']=='ready';assert client.get(api).json()['total']==3
                assert outsider.get(api).status_code==404
                expect(p.locator('#main')).to_have_attribute('data-fast-interview','true');layout()
                p.locator('#call-start').click();expect(p.locator('#cloud-voice-consent')).to_be_visible();p.locator('#cloud-consent-accept').click()
                p.wait_for_url('**/guest/score/'+sid,timeout=90000);layout()
                with factory() as db:
                    item=db.get(GuestInterview,sid);state=guest.state_of(item)
                    assert state['finished'] and state['fast_interview'] and len(state['answers'])==3
                    assert all(a.get('speech_source')=='hosted_stt' and not a.get('skipped') for a in state['answers'])
                assert voice.stt_calls==3 and all(finished for _,finished in reviews.calls)
                expect(p.locator('#score-review-status')).to_contain_text('3 answers resolved',timeout=45000)
                p.locator('#guest-claim').click();p.wait_for_url('**/guest/report/'+sid);layout()
                expect(p.locator('#report-review-status')).to_contain_text('3 of 3 answers resolved')
                tabs=p.locator('[data-category-tab]').evaluate_all('els=>els.map(e=>e.dataset.categoryTab)');assert len(tabs)==11
                for tab in tabs:
                    picker=p.locator('#report-sections-toggle')
                    if picker.is_visible() and picker.get_attribute('aria-expanded')!='true':picker.click()
                    p.locator(f'[data-category-tab={tab}]').click();expect(p.locator(f'#panel-{tab}')).to_be_visible();layout()
                if p.locator('#report-sections-toggle').is_visible():p.locator('#report-sections-toggle').click()
                p.locator('[data-category-tab=questions]').click()
                expect(p.locator('[data-report-question]')).to_have_count(3)
                first=p.locator('#report-question-1');expect(first).to_contain_text('I verified the artifact condition.')
                first.locator('[data-answer-tab=improve]').click();expect(first.locator('[data-answer-panel=improve]')).to_contain_text('Explain how you verified the result.')
                p.goto(BASE+'/guest/history');expect(p.locator('[data-history-row]')).to_have_count(1);layout()
                assert outsider.get('/guest/report/'+sid).status_code==404
                assert not external and not errors,(external,errors)
                p.screenshot(path=str(Path(gettempdir())/f'ic-phase6-{profile}-history.png'))
                print(profile,'PASS: three hosted answers, real durable review, eleven report categories and history; no external calls',flush=True)
                context.close()
        finally:engine.dispose()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--profile',choices=tuple(PROFILES));args=parser.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--autoplay-policy=no-user-gesture-required'])
        try:
            for profile in ([args.profile] if args.profile else PROFILES):run(browser,profile)
        finally:browser.close()

if __name__=='__main__':main()
