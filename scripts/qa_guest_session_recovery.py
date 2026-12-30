"""Disposable browser acceptance of reconnect and ambiguous answer acknowledgement."""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from tests.test_phase2_voice_routes import VoiceRouteTests
from tests import test_guest_security_readiness as fx

parser=argparse.ArgumentParser()
parser.add_argument("--fast",action="store_true")
args=parser.parse_args()
fixture=VoiceRouteTests()
fixture.setUp()
try:
    data=fixture.fixture.payload()
    data["duration_seconds"]=300
    agent=None
    if args.fast:
        from tests.test_fast_interview import SlowReview
        agent=SlowReview()
        fixture.fixture.app.state.guest_agents=agent
        data.update(live=True,fast_interview=True)
    result=fixture.client.post(fx.API,json=data,headers=fx.WRITE)
    assert result.status_code==201,result.status_code
    sid=result.json()["url"].rsplit("/",1)[-1]
    endpoint=fx.API+"/"+sid
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True,args=[
            "--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
        ctx=browser.new_context(viewport={"width":390,"height":844},permissions=["camera","microphone"],is_mobile=True,has_touch=True)
        ctx.add_init_script("""window.SpeechRecognition=class {
          static async available(){return 'available'}
          start(){window.rec=this;this.onstart?.()}
          stop(){this.onend?.()}
          abort(){}
        };SpeechRecognition.prototype.processLocally=true;
        Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[{lang:'en-US',localService:true,name:'QA voice',voiceURI:'qa-voice',default:true}]});
        window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
        speechSynthesis.speak=u=>{u.onstart?.();setTimeout(()=>u.onend?.(),80)};
        try{sessionStorage.setItem('ic:guest-audio',JSON.stringify({voice:'qa-voice',rate:1}));
            localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));
            sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
        faults={"initial":True,"answer":"after","posts":0}
        def route(r):
            u=urlsplit(r.request.url)
            if u.hostname!="testserver":return r.abort()
            method=r.request.method
            if u.path==endpoint and method=="GET" and faults["initial"]:
                faults["initial"]=False
                return r.abort()
            if u.path==endpoint+"/answer":
                faults["posts"]+=1
                if faults["answer"]=="before":
                    faults["answer"]=None
                    return r.abort()
            res=fixture.client.request(method,u.path+("?" + u.query if u.query else ""),
                headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
            if u.path==endpoint+"/answer" and faults["answer"]=="after":
                assert res.status_code==200,res.status_code
                faults["answer"]=None
                return r.abort()
            r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
        ctx.route("**/*",route)
        p=ctx.new_page();p.set_default_timeout(12000);errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
        p.goto(fx.ORIGIN+"/guest/studio/"+sid)
        if args.fast:expect(p.locator("#main")).to_have_attribute("data-fast-interview","true")
        expect(p.locator("#ic-session-retry")).to_be_visible()
        expect(p.locator("#call-start")).to_be_disabled()
        p.locator("#ic-session-retry").click()
        expect(p.locator("#call-start")).to_be_enabled()
        assert faults["posts"]==0
        print("Initial session load failure: explicit status retry recovered")
        def resume():
            p.locator("#call-start").click()
            expect(p.locator("#main")).to_have_attribute("data-call-state","active")
        def speak(text):
            p.locator(".call-stage[data-listening=true]").wait_for()
            p.evaluate("window.rec.onspeechstart?.()")
            expect(p.locator("#turn-clock-label")).to_have_text("Answer time remaining")
            p.evaluate("t=>{window.rec.onspeechend?.();window.rec.onresult({resultIndex:0,results:[Object.assign([{transcript:t}],{isFinal:true})]})}",text)
            p.locator("#send-turn").click()
        resume()
        first="I checked the source counts against the sample."
        speak(first)
        expect(p.locator("#ic-transcript-saved [data-saved-index='0']")).to_contain_text(first,timeout=20000)
        expect(p.locator("#guest-progress")).to_have_js_property("value",1)
        assert faults["posts"]==1 and [x["text"] for x in fixture.data(sid)["answers"]]==[first]
        expect(p.locator("#call-start")).to_have_text("Start call")
        print("Acknowledgement lost after commit: authoritative reload, saved once")
        resume()
        faults["answer"]="before"
        second="I compared the results and investigated the difference."
        speak(second)
        expect(p.locator("#main")).to_have_attribute("data-call-state","paused")
        expect(p.locator("#ic-session-retry")).to_be_hidden()
        expect(p.locator("#answer")).to_have_value(second)
        assert faults["posts"]==2 and len(fixture.data(sid)["answers"])==1
        resume()
        p.locator("#send-turn").click()
        expect(p.locator("#guest-progress")).to_have_js_property("value",2)
        assert faults["posts"]==3 and [x["text"] for x in fixture.data(sid)["answers"]]==[first,second]
        print("Write lost before commit: in-memory answer retained, explicit retry saved once")
        ctx.set_offline(True)
        expect(p.locator("#ic-session-retry")).to_be_visible()
        expect(p.locator("#call-start")).to_be_disabled()
        ctx.set_offline(False)
        expect(p.locator("#ic-session-retry")).to_be_hidden()
        expect(p.locator("#main")).to_have_attribute("data-call-state","paused")
        assert faults["posts"]==3 and len(fixture.data(sid)["answers"])==2
        assert not errors,errors
        print("Offline/online: media paused, authoritative status checked, no automatic answer writes")
        if args.fast:
            assert agent.calls==[]
            finish=fixture.client.post(endpoint+"/finish",headers=fx.WRITE,json={})
            assert finish.status_code==200
            p.goto(fx.ORIGIN+"/guest/score/"+sid)
            expect(p.locator("#guest-score")).to_have_attribute("data-pending","true")
            from app.modules.interviews.guest_routes import recover_pending_reviews
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(lambda:asyncio.run(recover_pending_reviews(fixture.factory,agent,repair_orphans=False))).result()
            assert agent.calls==[(0,True),(1,True)]
            expect(p.locator("#guest-score")).to_have_attribute("data-pending","false",timeout=15000)
            print("Fast mode: zero live AI review calls, score review starts only after finish")
        browser.close()
finally:
    fixture.doCleanups()
