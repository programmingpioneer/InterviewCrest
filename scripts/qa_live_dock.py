"""Isolated live-room dock visual and interaction checks; no live server."""
from scripts.qa_guest_devices import complete_device_checks

from pathlib import Path
from scripts.qa_avatar_camera import *
from playwright.sync_api import expect

SIZES=[(320,568),(360,800),(390,844),(398,650),(430,932),(501,850),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]
def run():
    out=Path(gettempdir())/"ic-live-dock-qa";out.mkdir(exist_ok=True)
    with TemporaryDirectory() as t:
        db=Path(t)/"dock.sqlite"
        engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(db,BASE);app.state.guest_agents=None;app.state.studio_voice_provider=WindowsStudioVoice()
        with app.state.session_factory.begin() as s:
            s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        client=TestClient(app,base_url=BASE)
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(channel="msedge",headless=True,args=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
                ctx=b.new_context(viewport={"width":390,"height":844},permissions=["camera","microphone"])
                static={}
                def route(r):
                    u=urlsplit(r.request.url)
                    if u.hostname!="testserver":return r.abort()
                    if u.path.startswith("/v2-static/") and u.path in static:return r.fulfill(**static[u.path])
                    res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
                    payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
                    if u.path.startswith("/v2-static/") and res.status_code==200:static[u.path]=payload
                    r.fulfill(**payload)
                ctx.route("**/*",route)
                ctx.add_init_script("""window.SpeechRecognition=class{static async available(){return 'available'}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;
                try{localStorage.setItem("ic:cookie-consent:v1",JSON.stringify({version:1,choice:"essential",expires:Date.now()+86400000}))}catch{}""")
                p=ctx.new_page();errors=[];p.on("pageerror",lambda e:errors.append(str(e)))
                p.goto(BASE+"/guest/setup")
                p.locator("#camera-toggle").click()
                expect(p.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=16000)
                p.locator("#guest-role-search").fill("Software Engineer")
                p.get_by_role("option",name="Software Engineer",exact=True).click()
                complete_device_checks(p)
                p.locator("#enter-room-btn").click();p.wait_for_url("**/guest/studio/*")
                expect(p.locator("#call-start")).to_be_visible()
                dock=p.locator('[aria-label="Call controls"]')
                assert dock.evaluate("el=>el.closest('[aria-label=\\\"Live voice and camera call stage\\\"]')!==null"),"Dock detached from stage"
                assert dock.locator("#read-question").count()==1 and dock.locator("#dictate-answer").count()==1
                assert dock.evaluate("el=>getComputedStyle(el).backgroundColor==='rgb(33, 39, 44)'"),"Dock not dark slate"
                for w,h in SIZES:
                    p.set_viewport_size({"width":w,"height":h})
                    p.wait_for_timeout(80)
                    issue=dock.evaluate("""el=>{let d=el.getBoundingClientRect(),fixed=getComputedStyle(el).position==='fixed';if(document.documentElement.scrollWidth>innerWidth+1)return 'overflow';if(fixed&&(d.bottom>innerHeight+1||d.top<0))return 'fixed controls not reachable';for(let b of el.querySelectorAll('button')){let r=b.getBoundingClientRect();if(r.width&&r.height&&(r.height<43||r.left<d.left||r.right>d.right+1||r.top<d.top||r.bottom>d.bottom+1))return b.id+' clipped/small '+r.height}return ''}""")
                    assert not issue,(w,h,issue)
                    if w<=600:
                        assert dock.evaluate("el=>getComputedStyle(el).display==='grid'"), (w,"mobile control layout")
                        assert dock.evaluate("""el=>{let a=el.querySelector('#call-start').getBoundingClientRect(),t=el.querySelector('#ic-turn-time').getBoundingClientRect(),m=el.querySelector('#dictate-answer').getBoundingClientRect();return Math.abs(a.top-t.top)<2&&m.top>=a.bottom&&el.getBoundingClientRect().height<=136}"""),(w,"mobile two-row order")

                    if w in (390,1366,844):p.screenshot(path=str(out/f"room-{w}.png"))
                assert not errors,errors
                b.close()
                print(f"Live dock PASS: {len(SIZES)} isolated viewport checks, preserved Repeat/Mic controls, dark stage and no browser errors")
        finally:client.close();app.state.engine.dispose()

if __name__=="__main__":run()
