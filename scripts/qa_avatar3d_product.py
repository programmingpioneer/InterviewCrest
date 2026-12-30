"""Disposable real-browser test: 3D models, selected identity, interviewer-only
audio worklet, responsive layout, stop/reset, low-device fallback. No providers.
"""
import argparse,json,sys,socket,threading,time
from contextlib import contextmanager
import uvicorn
from datetime import datetime,timedelta,timezone
from ipaddress import ip_address
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from starlette.responses import Response
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from time import monotonic
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
@contextmanager
def run_server(db,speech):
    sock=socket.socket();sock.bind(("127.0.0.1",0));sock.listen()
    base=f"https://127.0.0.1:{sock.getsockname()[1]}"
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"127.0.0.1")])
    now=datetime.now(timezone.utc)
    cert=x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]),critical=False).sign(key,hashes.SHA256())
    cert_path=db.parent/"fixture-cert.pem";key_path=db.parent/"fixture-key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    app=create_connected_app(db,base);app.state.guest_agents=None
    with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
    @app.get("/qa-prompt.wav")
    def local_fixture():return Response(speech,media_type="audio/wav")
    server=uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=sock.getsockname()[1],access_log=False,log_level="warning",ssl_certfile=str(cert_path),ssl_keyfile=str(key_path)))
    thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True);thread.start()
    deadline=monotonic()+15
    while not server.started and monotonic()<deadline:time.sleep(.05)
    try:
        assert server.started
        yield base
    finally:
        server.should_exit=True;thread.join(timeout=10);sock.close();app.state.session_factory.kw["bind"].dispose()


def wait(page,expr,seconds=40):
    deadline=monotonic()+seconds
    while monotonic()<deadline:
        if page.evaluate(expr):return
        page.wait_for_timeout(200)
    raise AssertionError("Browser timeout: "+expr+" state="+str(page.locator("[data-interviewer-avatar]").get_attribute("data-avatar-mode")))

def main():
    arg=argparse.ArgumentParser();arg.add_argument("--speech",required=True,type=Path);args=arg.parse_args()
    speech=args.speech.read_bytes();assert speech[:4]==b"RIFF" and len(speech)<2_000_000
    out=Path(gettempdir())/"ic-avatar3d-product";out.mkdir(exist_ok=True)
    with TemporaryDirectory(ignore_cleanup_errors=True) as t:
        db=Path(t)/"fixture.sqlite";engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
        with run_server(db,speech) as BASE,sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True,args=["--autoplay-policy=no-user-gesture-required","--enable-unsafe-swiftshader","--ignore-certificate-errors","--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
            external=[];requests=[];errors=[];voice_requests=[]
            def intercept(r):
                u=urlsplit(r.request.url)
                if u.path=="/api/v1/voice/preview" and r.request.method=="POST":
                    voice_requests.append(u.path);return r.fulfill(status=200,body=speech,content_type="audio/wav")
                if r.request.url.startswith(("blob:"+BASE,"data:")):return r.continue_()
                if not r.request.url.startswith(BASE+"/"):external.append("external");return r.abort()
                if u.path.startswith("/avatar3d-v1/") or u.path.startswith("/v2-static/avatar3d-v1/"):requests.append(u.path)
                r.continue_()
            def context(low=False):
                c=browser.new_context(viewport={"width":390,"height":844},reduced_motion="no-preference",ignore_https_errors=True,permissions=["camera"])
                c.route("**/*",intercept)
                c.add_init_script(f"""Object.defineProperty(navigator,'deviceMemory',{{get:()=>{2 if low else 8}}});Object.defineProperty(navigator,'hardwareConcurrency',{{get:()=>{2 if low else 8}}});try{{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({{version:1,choice:'essential',expires:Date.now()+86400000}}))}}catch{{}};Object.defineProperty(speechSynthesis,'getVoices',{{value:()=>[{{voiceURI:'qa:David',name:'Microsoft David',lang:'en-US',localService:true,default:true}},{{voiceURI:'qa:Zira',name:'Microsoft Zira',lang:'en-US',localService:true,default:false}}]}});""")
                return c
            c=context();page=c.new_page();page.on("pageerror",lambda e:errors.append(str(e)[:180]));page.on("console",lambda m:errors.append(m.text[:180]) if m.type=="error" and ("Content Security Policy" in m.text or "GLTFLoader" in m.text) else None)
            page.goto(BASE+"/")
            assert not requests,"avatar weights must not load on landing"
            page.goto(BASE+"/guest/setup");wait(page,"!!window.ICAvatar")
            def choose(v,name,identity):
                page.locator("#voice-picker-trigger").click()
                page.locator("#voice-picker-list [data-voice-value='"+v+"']").click()
                expect(page.locator("[data-interviewer-name]")).to_have_text(name)
                expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity",identity)
            choose("qa:David","David","alex")
            wait(page,"document.querySelector('[data-interviewer-avatar]').dataset.avatarMode==='3d'")
            assert page.locator(".ic-avatar3d-layer canvas").count()==1
            page.locator(".ic-interviewer-choice").screenshot(path=str(out/"male-config.png"))
            assert not any("ensemble-scarf.glb" in p for p in requests), "male must not request female garment"
            choose("qa:Zira","Zira","maya")
            wait(page,"document.querySelector('[data-interviewer-avatar]').dataset.avatarMode==='3d'")
            assert page.locator(".ic-avatar3d-layer canvas").count()==1
            assert any("ensemble-scarf.glb" in p for p in requests), "female must request fitted garment"
            expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-avatar-detail","standard")
            for w,h in [(320,568),(390,844),(768,1024),(1440,900),(844,390)]:
                page.set_viewport_size({"width":w,"height":h});assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
            page.set_viewport_size({"width":390,"height":844});page.locator(".ic-interviewer-choice").screenshot(path=str(out/"female-config.png"))
            # Connect the actual local HeadAudio node to the same AudioBufferSource used
            # for audible synthetic speech. Candidate microphone is never opened.
            page.evaluate("""()=>{window.__qaStarted=0;window.__qaEnded=0;window.__qaVoice=window.ICCloudVoice.preview('cloud:autumn',1,{start:()=>window.__qaStarted++,end:()=>window.__qaEnded++,error:()=>window.__qaError=true});window.__qaVoice.begin()}""")
            wait(page,"window.__qaStarted===1&&document.querySelector('[data-interviewer-avatar]').dataset.avatarLipSync==='audio'",20)
            page.locator(".ic-interviewer-choice").screenshot(path=str(out/"female-speaking.png"))
            wait(page,"window.__qaEnded===1",20)
            wait(page,"!document.querySelector('[data-interviewer-avatar]').dataset.avatarLipSync",6)
            assert not page.evaluate("!!window.__qaError")
            # Stopping active audio must not fire a late end or restart the mouth.
            page.evaluate("""()=>{window.__qaVoice=window.ICCloudVoice.preview('cloud:autumn',1,{start:()=>window.__qaStarted++,end:()=>window.__qaEnded++,error:()=>window.__qaError=true});window.__qaVoice.begin()}""")
            wait(page,"window.__qaStarted===2",15)
            page.evaluate("window.__qaVoice.stop()")
            wait(page,"!document.querySelector('[data-interviewer-avatar]').dataset.avatarLipSync",6)
            assert page.evaluate("window.__qaEnded===1&&!window.__qaError")
            # Selected camera look is carried into the real disposable Live Room.
            page.locator("[data-camera-look='soft']").click()
            page.locator("#camera-intensity").fill("85")
            # Create a real disposable curated interview and enter its Live Room.
            result=page.evaluate('''async()=>{const response=await fetch('/api/v1/guest-interviews',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({attempt:crypto.randomUUID(),role:1,level:'entry',focus:'balanced',article:'',live:true,duration_seconds:60})});const data=await response.json();if(!response.ok)return {status:response.status};const id=data.url.split('/').pop();window.ICCameraLook.persistForSession(id);window.ICCamera.persistForSession(id);sessionStorage.setItem('ic:guest-audio:'+id,JSON.stringify({voice:'qa:Zira',voiceName:'Zira',rate:1}));return {status:response.status,url:data.url}}''')
            assert result["status"]==201,result
            page.goto(BASE+result["url"])
            wait(page,"window.ICAvatar&&document.querySelector('[data-interviewer-avatar]').dataset.avatarMode==='3d'")
            expect(page.locator("[data-interviewer-name]")).to_have_text("Zira")
            expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity","maya")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.locator("[data-interviewer-avatar]").screenshot(path=str(out/"female-live-room.png"))
            expect(page.locator("#camera-preview")).to_have_attribute("data-camera-filter","soft")
            expect(page.locator("#camera-preview")).to_have_attribute("data-camera-intensity","85")
            assert page.evaluate("()=>window.ICCamera.ensure()")
            wait(page,"window.ICCamera.ready()")
            # Read actual turn-state interface while the fixture camera is active.
            page.evaluate("()=>{const r=document.querySelector('main[data-guest]');r.dataset.callState='active';r.dataset.listening='true';r.dataset.saving='false';r.dataset.recovering='false'}")
            wait(page,"document.querySelector('[data-interviewer-avatar]').dataset.avatarPhase==='listening'")
            page.evaluate("()=>{document.querySelector('main[data-guest]').dataset.saving='true'}")
            wait(page,"document.querySelector('[data-interviewer-avatar]').dataset.avatarPhase==='thinking'")
            page.evaluate("()=>{const r=document.querySelector('main[data-guest]');r.dataset.saving='false';r.dataset.listening='false';r.dataset.callState='paused';window.ICCamera.stop('QA camera stopped.')}")
            wait(page,"document.querySelector('[data-interviewer-avatar]').dataset.avatarPhase==='idle'")
            assert not page.evaluate("window.ICCamera.ready()")
            # Inspect a larger version of the same live-room canvas to catch cloth
            # clipping at the shoulders, while keeping the actual layout proof above.
            page.locator("[data-interviewer-avatar]").evaluate("(el)=>{el.style.width='320px';el.style.height='300px';el.style.maxWidth='none';el.style.flex='0 0 320px'}")
            page.wait_for_timeout(400)
            page.locator("[data-interviewer-avatar]").screenshot(path=str(out/"female-detail.png"))
            assert not errors,errors
            c.close()
            # Capable desktop genuinely initializes material-only skin detail.
            c=context();page=c.new_page();page.set_viewport_size({"width":1440,"height":900})
            page.on("pageerror",lambda e:errors.append(str(e)[:180]))
            page.goto(BASE+"/guest/setup");wait(page,"!!window.ICAvatar")
            choose("qa:Zira","Zira","maya")
            wait(page,"document.querySelector('[data-interviewer-avatar]').dataset.avatarMode==='3d'")
            expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-avatar-detail","skin-detail")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.locator(".ic-interviewer-choice").screenshot(path=str(out/"female-desktop-detail.png"))
            c.close()
            before=len(requests)
            c=context(low=True);page=c.new_page();page.goto(BASE+"/guest/setup");wait(page,"!!window.ICAvatar")
            page.locator("#voice-picker-trigger").click();page.locator("#voice-picker-list [data-voice-value='qa:David']").click()
            expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-avatar-mode","fallback")
            expect(page.locator(".ic-interviewer-portrait")).to_be_visible()
            assert page.locator("[data-female-hijab]").count()==0
            page.locator("#voice-picker-trigger").click();page.locator("#voice-picker-list [data-voice-value='qa:Zira']").click()
            expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-avatar-mode","fallback")
            expect(page.locator("[data-female-hijab]")).to_be_visible()
            page.locator("[data-interviewer-avatar]").screenshot(path=str(out/"female-fallback.png"))
            assert not len(requests)>before
            c.close();browser.close()
            assert not external
            print(json.dumps({"real_models":2,"responsive_layouts":5,"actual_head_audio":True,"mocked_hosted_playback":len(voice_requests),"camera_coexistence":True,"camera_look_carried":True,"listening_thinking":True,"desktop_skin_detail":True,"mobile_light_skin":True,"live_room":True,"stop_reset":True,"2d_fallback":True,"landing_lazy":True,"external_requests":len(external),"browser_errors":len(errors)}),flush=True)
if __name__=="__main__":main()
