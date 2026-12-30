"""Synthetic browser microphone + server-mocked cloud TTS/STT; no live API."""
import sys
from urllib.parse import urlsplit
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from tests.test_phase2_voice_routes import VoiceRouteTests,FakeVoice
from tests import test_guest_security_readiness as fx
from app.integrations.groq_voice import VoiceUnavailable

SIZES=[(320,720),(360,780),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]
def layouts(page,label):
    for w,h in SIZES:
        page.set_viewport_size({"width":w,"height":h})
        page.wait_for_timeout(80)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(label,w,h)
        if "--room-polish" in sys.argv and label.startswith("Live room"):
            assert page.evaluate("""()=>{const r=s=>document.querySelector(s).getBoundingClientRect(),a=r('[data-interviewer-avatar]'),c=r('.ic-camera-viewport'),n=r('[data-interviewer-name]'),t=r('#camera-status');return Math.abs(a.top-c.top)<2&&Math.abs(a.width-c.width)<2&&Math.abs(a.height-c.height)<2&&n.bottom<=a.top+1&&t.top>=c.bottom-1}"""),(label,w,h,"aligned participant frames")
    page.set_viewport_size({"width":390,"height":844})
    print(label, len(SIZES), "layout widths passed")

fixture=VoiceRouteTests();fixture.setUp()
try:
    provider=FakeVoice();fixture.fixture.app.state.cloud_voice_provider=provider
    original_speak=provider.speak
    calls={"speak":0,"hits":0}
    prefetch_mode="--prefetch" in sys.argv
    cache={}
    async def fail_third(text,voice_id,session_id,*,owner=None):
        calls["speak"]+=1
        if calls["speak"]==3 and not prefetch_mode:raise VoiceUnavailable("unavailable",503)
        key=(text,voice_id,session_id,owner)
        if prefetch_mode and key in cache:
            calls["hits"]+=1
            return cache[key],True
        audio,hit=await original_speak(text,voice_id,session_id,owner=owner)
        if prefetch_mode:cache[key]=audio
        return audio,hit
    provider.speak=fail_third
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True,args=[
            "--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream","--autoplay-policy=no-user-gesture-required"])
        ctx=browser.new_context(viewport={"width":390,"height":844},permissions=["camera","microphone"],is_mobile=True,has_touch=True)
        ctx.add_init_script("""Object.defineProperty(window,'SpeechRecognition',{value:undefined,configurable:true});
        Object.defineProperty(window,'webkitSpeechRecognition',{value:undefined,configurable:true});
        const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
        navigator.mediaDevices.getUserMedia=async function(constraints){if(constraints.audio&&!constraints.video){
          const ac=new AudioContext();await ac.resume();const osc=ac.createOscillator(),gain=ac.createGain(),dest=ac.createMediaStreamDestination();
          gain.gain.setValueAtTime(0,ac.currentTime);gain.gain.setValueAtTime(.22,ac.currentTime+.3);gain.gain.setValueAtTime(0,ac.currentTime+1.5);
          osc.connect(gain);gain.connect(dest);osc.start();osc.stop(ac.currentTime+2);
          const track=dest.stream.getAudioTracks()[0],stop=track.stop.bind(track);track.stop=()=>{stop();ac.close().catch(()=>{});};
          return dest.stream;}return original(constraints);};
        try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
        requests=[]
        recover_answer="--recover-answer" in sys.argv
        recover_transcript="--recover-transcript" in sys.argv
        def route(r):
            u=urlsplit(r.request.url)
            if u.hostname!="testserver":return r.abort()
            requests.append((r.request.method,u.path))
            if recover_answer and u.path.endswith("/answer") and sum(path.endswith("/answer") for _,path in requests)==1:return r.abort()
            if recover_transcript and u.path.endswith("/voice/transcribe") and sum(path.endswith("/voice/transcribe") for _,path in requests)==1:return r.abort()
            res=fixture.client.request(r.request.method,u.path+("?"+u.query if u.query else ""),
                headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
            r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
        ctx.route("**/*",route);p=ctx.new_page();p.set_default_timeout(18000);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto(fx.ORIGIN+"/guest/setup")
        expect(p.locator("#ic-speech-readiness")).to_contain_text("Cloud transcription ready")
        expect(p.locator("#summary-speech-tile")).to_contain_text("Cloud speech")
        expect(p.locator("#voice-select option[value='cloud:austin']")).to_have_count(1)
        layouts(p,"Configure")
        # Use the real Configure readiness and selected provider without browser STT.
        title="Museum Curator" if prefetch_mode else "Data Analyst"
        p.locator("#guest-role-search").click();p.locator("#guest-role-search").fill(title)
        p.get_by_role("option",name=title,exact=True).click()
        if prefetch_mode:
            p.locator('[data-quick-min="5 min"]').click()
        p.locator("#voice-picker-trigger").click()
        p.locator("#voice-picker-list [data-voice-value='cloud:austin']").click()
        p.locator("#btn-preview-voice").click()
        expect(p.locator("#voice-preview-status")).to_contain_text("Sample finished",timeout=15000)
        p.locator("#mic-toggle").click()
        expect(p.locator("#mic-toggle")).to_have_attribute("data-tested","true",timeout=15000)
        p.locator("#camera-toggle").click()
        expect(p.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=15000)
        if "--room-polish" in sys.argv:
            expect(p.locator("#camera-pill")).to_have_attribute("data-ready","true")
            expect(p.locator("#camera-pill")).to_have_text("Ready")
            p.locator('[data-camera-look="soft"]').click()
            p.locator('#camera-intensity').fill('85')
            assert p.evaluate("document.querySelector('#camera-status').getBoundingClientRect().top>=document.querySelector('#camera-preview-box').getBoundingClientRect().bottom")
            from tempfile import gettempdir
            p.locator('#ic-camera-check-card').screenshot(path=str(Path(gettempdir())/'ic-phase5-config-device-390.png'))
        expect(p.locator("#enter-room-btn")).to_have_attribute("aria-disabled","false",timeout=15000)
        p.locator("#enter-room-btn").click()
        p.wait_for_url("**/guest/studio/*")
        expect(p.locator("#call-start")).to_be_enabled()
        expect(p.locator("#answer[data-role=transcript-buffer]")).to_be_hidden()
        assert p.locator("textarea:visible,input[type=text]:visible").count()==0
        assert p.locator("#answer").get_attribute("tabindex")=="-1"
        if "--room-polish" in sys.argv:
            expect(p.locator("#camera-preview")).to_have_attribute("data-camera-filter","soft")
            expect(p.locator("#camera-preview")).to_have_attribute("data-camera-intensity","85")
            expect(p.locator("#main")).to_have_attribute("data-camera-ready","true",timeout=16000)
            p.evaluate("window.ICCameraLook.observe=()=>({light:'dim',motion:'steady'})")
            expect(p.locator('#ic-camera-tip')).to_contain_text('Lighting is dim',timeout=12000)
            expect(p.locator('#cam-preview-label')).to_be_hidden()
            assert p.evaluate("document.querySelector('#ic-camera-tip').getBoundingClientRect().top>=document.querySelector('.ic-camera-viewport').getBoundingClientRect().bottom")
            assert p.locator('#ic-camera-tip').evaluate("el=>getComputedStyle(el).animationName!=='none'")
            p.emulate_media(reduced_motion='reduce')
            assert p.locator('#ic-camera-tip').evaluate("el=>getComputedStyle(el).animationName==='none'")
            p.emulate_media(reduced_motion='no-preference')
            p.locator('.ic-participants').screenshot(path=str(Path(gettempdir())/'ic-phase5-room-390.png'))
            p.evaluate("document.querySelector('#camera-preview').srcObject.getVideoTracks()[0].dispatchEvent(new Event('ended'))")
            expect(p.locator('#retry-camera')).to_be_visible()
            expect(p.locator('#ic-camera-tip')).to_be_hidden()
            expect(p.locator('#camera-status')).to_contain_text('Camera disconnected')
            p.locator('#retry-camera').click()
            expect(p.locator('#main')).to_have_attribute('data-camera-ready','true',timeout=16000)
            expect(p.locator('#retry-camera')).to_be_hidden()
            expect(p.locator('#camera-preview')).to_have_attribute('data-camera-filter','soft')
            p.set_viewport_size({'width':1440,'height':900})
            p.locator('.ic-participants').screenshot(path=str(Path(gettempdir())/'ic-phase5-room-1440.png'))
            p.set_viewport_size({'width':390,'height':844})
            print('Camera guidance below frame, reduced motion, live track retry and persisted look verified.')
        layouts(p,"Live room before call")
        p.locator("#call-start").click()
        expect(p.locator("#cloud-voice-consent")).to_be_visible()
        p.evaluate("""() => {
            const main=document.querySelector('main[data-guest]');
            window.__captionStates=[];
            const read=()=>{const label=document.getElementById('captions-status-pill').textContent;
              const stream=document.getElementById('caption-stream-label').textContent;
              const message=document.getElementById('ic-caption-empty').textContent;
              const quiet=Number(main.dataset.quietUntil||0);
              window.__captionStates.push({label,stream,message,quiet});
            };
            const obs=new MutationObserver(read);
            for(const id of ['captions-status-pill','caption-stream-label','ic-caption-empty'])obs.observe(document.getElementById(id),{childList:true,characterData:true,subtree:true});
            obs.observe(main,{attributes:true,attributeFilter:['data-quiet-until']});
            read();
        }""")
        p.locator("#cloud-consent-accept").click()
        if recover_transcript:
            expect(p.locator("#cloud-retry")).to_be_visible(timeout=30000)
            assert provider.stt_calls==0
            ctx.set_offline(True)
            expect(p.locator("#ic-session-retry")).to_be_visible()
            ctx.set_offline(False)
            expect(p.locator("#ic-session-retry")).to_be_hidden()
            tts_before=calls["speak"]
            p.locator("#call-start").click()
            expect(p.locator("#main")).to_have_attribute("data-call-state","active")
            expect(p.locator("#cloud-retry")).to_be_visible()
            expect(p.locator("#cloud-voice-message")).to_contain_text("Recording is ready to retry")
            assert calls["speak"]==tts_before and provider.stt_calls==0
            p.locator("#cloud-retry").click()
            print("In-memory recording retried explicitly after reconnect")
        if recover_answer:
            expect(p.locator("#main")).to_have_attribute("data-call-state","paused",timeout=30000)
            expect(p.locator("#ic-session-retry")).to_be_hidden(timeout=10000)
            sid=p.url.rsplit("/",1)[-1]
            assert not fixture.data(sid)["answers"]
            assert p.evaluate("!!window.ICCloudVoice.pendingId()")
            expect(p.locator("#answer")).to_have_value("I verified the artifact condition.")
            p.locator("#call-start").click()
            expect(p.locator("#main")).to_have_attribute("data-call-state","active")
            p.locator("#send-turn").click()
            print("Hosted pending transcript survived lost answer request and explicit resume")
        expect(p.locator("#guest-progress")).to_have_js_property("value",1,timeout=30000)
        states=p.evaluate("window.__captionStates")
        assert any(x["label"]=="Recording" and x["stream"]=="Hosted" and "after" in x["message"] for x in states),states[-12:]
        assert any(x["label"]=="Transcribing" and x["stream"]=="Hosted" for x in states),states[-12:]
        assert any(x["quiet"]>0 for x in states),states[-12:]
        assert provider.stt_calls>=1 and provider.tts_calls>=2
        assert any(path.endswith("/voice/recording-stop") for _,path in requests)
        assert any(path.endswith("/voice/transcribe") for _,path in requests)
        assert any(path.endswith("/answer") for _,path in requests)
        assert not errors,errors
        sid=p.url.rsplit("/",1)[-1]
        state=fixture.data(sid)
        assert state["answers"][0]["text"]=="I verified the artifact condition."
        assert state["answers"][0]["speech_source"]=="hosted_stt"
        p.screenshot(path=str(Path.home()/"AppData/Local/Temp/ic-phase2-hosted-room-390.png"))
        print("Cloud STT readiness, hosted preview, consent, recording-stop, actual WebM, mocked STT/TTS and same-session saved answer passed")
        if prefetch_mode:
            expect(p.locator("#guest-progress")).to_have_js_property("value",2,timeout=30000)
            # The stable core question was warmed during the preceding spoken turn.
            p.wait_for_timeout(1500)
            assert any(path.endswith("/voice/prefetch") for _,path in requests)
            assert calls["hits"]>=1,calls
            assert len(fixture.data(sid)["answers"])>=2
            p.locator("#cloud-revoke-voice").click()
            expect(p.locator("#cloud-voice-message")).to_contain_text("permission withdrawn",timeout=15000)
            assert not fixture.data(sid)["voice"]["consent"]["granted"]
            assert not errors,errors
            print("Fast hosted voice: prepared next core warmed once; correct playback cache hit; consent revoked without losing answers")
            browser.close()
            sys.exit(0)
        expect(p.locator("#cloud-retry")).to_be_visible(timeout=20000)
        expect(p.locator("#cloud-voice-message")).to_contain_text("voice")
        p.locator("#cloud-retry").click()
        expect(p.locator("#cloud-retry")).to_be_hidden(timeout=20000)
        p.locator("#cloud-revoke-voice").click()
        expect(p.locator("#cloud-voice-message")).to_contain_text("permission withdrawn",timeout=15000)
        state=fixture.data(sid)
        assert not state["voice"]["consent"]["granted"]
        assert state["answers"][0]["text"]=="I verified the artifact condition."
        print("Hosted TTS failure, explicit retry and consent withdrawal preserve prior answer")
        original_caps=provider.capabilities
        provider.capabilities=lambda: {**original_caps(),"stt_ready":False,"fallback_reason":"quota"}
        p.goto(fx.ORIGIN+"/guest/setup")
        expect(p.locator("#ic-speech-recheck")).to_be_visible()
        expect(p.locator("#enter-room-btn")).to_have_attribute("aria-disabled","true")
        assert not errors,errors
        print("Unavailable hosted and browser STT: setup blocked with retry")
        browser.close()
finally:fixture.doCleanups()
