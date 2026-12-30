"""Actual product Configure UI/vision worker in a disposable browser session.
The recorded fixture is an explicitly supplied local QA portrait, not candidate video.
No cloud inference, emails, user DB, or real camera/mic access.
"""
from pathlib import Path
from tempfile import TemporaryDirectory,gettempdir
from urllib.parse import urlsplit
import argparse
import json
import sys
from time import monotonic

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageOps
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
BASE="https://testserver"


def video_fixture(image,path):
    # Y4M fake camera input at 24 fps, not a capture of a person using the app.
    rgb=ImageOps.pad(Image.open(image).convert("RGB"),(640,480),color=(45,49,53))
    y,u,v=rgb.convert("YCbCr").split()
    body=y.tobytes()+u.resize((320,240),Image.Resampling.BILINEAR).tobytes()+v.resize((320,240),Image.Resampling.BILINEAR).tobytes()
    with path.open("wb") as f:
        f.write(b"YUV4MPEG2 W640 H480 F24:1 Ip A1:1 C420jpeg\n")
        for _ in range(12):f.write(b"FRAME\n"+body)


def wait_predicate(page,expression,timeout=60):
    deadline=monotonic()+timeout
    while monotonic()<deadline:
        if page.evaluate(expression):return
        page.wait_for_timeout(200)
    raise AssertionError("Browser state timeout: "+expression)


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--portrait",type=Path,required=True);args=parser.parse_args()
    out=Path(gettempdir())/"ic-mediapipe-camera-qa";out.mkdir(exist_ok=True)
    with TemporaryDirectory(ignore_cleanup_errors=True) as t:
        root=Path(t);db=root/"disposable.sqlite";fixture=root/"camera.y4m";video_fixture(args.portrait,fixture)
        engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(db,BASE);app.state.guest_agents=None
        with app.state.session_factory.begin() as s:s.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True,args=[
                "--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream",
                "--use-file-for-fake-video-capture="+str(fixture),
                "--autoplay-policy=no-user-gesture-required"])
            external=[];model_requests=[];audio_requests=[];static_cache={};errors=[]
            def route(r):
                u=urlsplit(r.request.url)
                if u.hostname!="testserver":external.append("external");return r.abort()
                if "/mediapipe-0.10.32/" in u.path:model_requests.append(u.path)
                if "/mediapipe-audio-0.10.32/" in u.path:audio_requests.append(u.path)
                key=u.path+("?"+u.query if u.query else "")
                if u.path.startswith("/v2-static/") and key in static_cache:return r.fulfill(**static_cache[key])
                res=client.request(r.request.method,key,headers={k:v for k,v in r.request.headers.items() if k!="cookie"},content=r.request.post_data_buffer,follow_redirects=False)
                payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
                if u.path.startswith("/v2-static/") and res.status_code==200:static_cache[key]=payload
                r.fulfill(**payload)
            context=browser.new_context(viewport={"width":390,"height":844},permissions=["camera"],is_mobile=True,has_touch=True)
            context.route("**/*",route)
            context.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{};""")
            page=context.new_page();page.on("pageerror",lambda e:errors.append(type(e).__name__))
            page.goto(BASE+"/guest/setup")
            wait_predicate(page,"!!window.ICCamera&&!!window.ICFaceCamera")
            assert not model_requests,"vision weights loaded before camera opt-in"
            page.locator("[data-camera-look='blur']").click()
            expect(page.locator("[data-camera-look='blur']")).to_have_attribute("aria-pressed","true")
            assert not model_requests,"vision weights loaded without a camera"
            expect(page.locator("#camera-filter-status")).to_contain_text("Test camera to preview")
            started=monotonic()
            page.locator("#camera-toggle").click()
            expect(page.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=18000)
            wait_predicate(page,"window.ICFaceCamera.engine()==='mediapipe'",timeout=60)
            wait_predicate(page,"!document.querySelector('.ic-soft-face-overlay').hidden&&document.querySelector('.ic-soft-face-overlay').dataset.cameraFilter==='blur'",timeout=60)
            ready_ms=round((monotonic()-started)*1000)
            # At least the actual model and chosen background mask were used.
            assert any(x.endswith("face_landmarker.task") for x in model_requests)
            assert any(x.endswith("selfie_segmenter.tflite") for x in model_requests)
            expect(page.locator("#camera-filter-status")).to_have_text("Background blur active.")
            expect(page.locator("#camera-intensity-wrap")).to_be_visible()
            page.locator("#camera-intensity").fill("0")
            expect(page.locator(".ic-soft-face-overlay")).to_be_hidden()
            expect(page.locator("#camera-filter-status")).to_contain_text("Background blur off")
            page.locator("#camera-intensity").fill("85")
            expect(page.locator(".ic-soft-face-overlay")).to_be_visible(timeout=10000)
            expect(page.locator("#camera-intensity-value")).to_have_text("85%")
            wait_predicate(page,"Array.from(document.querySelector('#camera-select').options).some(x=>x.value.startsWith('device:'))")
            selected=page.locator("#camera-select option[value^='device:']").first.get_attribute("value")
            page.locator("#camera-select").select_option(selected)
            expect(page.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=17000)
            assert page.evaluate("(choice)=>document.querySelector('#camera-preview').srcObject.getVideoTracks()[0].getSettings().deviceId===choice.slice(7)",selected)
            wait_predicate(page,"!document.querySelector('.ic-soft-face-overlay').hidden&&document.querySelector('.ic-soft-face-overlay').dataset.cameraFilter==='blur'",timeout=60)
            expect(page.locator("#camera-preview-caption")).to_be_hidden()
            expect(page.locator(".ic-camera-status-bar")).to_be_hidden()
            for w,h in [(320,568),(390,844),(768,1024),(1440,900),(844,390)]:
                page.set_viewport_size({"width":w,"height":h})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(w,h)
                expect(page.locator("[data-camera-look='blur']")).to_have_attribute("aria-pressed","true")
            page.set_viewport_size({"width":390,"height":844})
            page.locator("#camera-preview-box").screenshot(path=str(out/"blur-390.png"))
            page.locator("[data-camera-look='original']").click()
            expect(page.locator(".ic-soft-face-overlay")).to_be_hidden()
            expect(page.locator("#camera-filter-status")).to_have_text("Original preview active.")
            page.locator("#camera-preview-box").screenshot(path=str(out/"original-390.png"))
            page.locator("[data-camera-look='natural']").click()
            expect(page.locator("#camera-filter-status")).to_have_text("Natural lighting active.")
            page.locator("#camera-preview-box").screenshot(path=str(out/"natural-390.png"))
            page.locator("[data-camera-look='warm']").click()
            expect(page.locator("#camera-filter-status")).to_have_text("Studio light active.")
            page.locator("#camera-preview-box").screenshot(path=str(out/"studio-390.png"))
            page.locator("[data-camera-look='soft']").click()
            wait_predicate(page,"window.ICFaceCamera.engine()==='mediapipe'")
            if page.evaluate("window.ICFaceCamera.faceState()==='centered'"):
                expect(page.locator("#camera-filter-status")).to_have_text("Soft skin active.",timeout=10000)
                expect(page.locator(".ic-soft-face-overlay")).to_be_visible()
                page.locator("#camera-intensity").fill("100")
                expect(page.locator("#camera-intensity-value")).to_have_text("100%")
                page.locator("#camera-preview-box").screenshot(path=str(out/"soft-390.png"))
                page.locator("#camera-intensity").fill("0")
                expect(page.locator(".ic-soft-face-overlay")).to_be_hidden()
                expect(page.locator("#camera-filter-status")).to_contain_text("Smoothing off")
                page.locator("#camera-intensity").fill("55")
            else:
                expect(page.locator("#camera-filter-status")).to_contain_text("Center your face")
            page.locator("[data-camera-look='original']").click()
            expect(page.locator(".ic-soft-face-overlay")).to_be_hidden()
            page.evaluate("window.ICCamera.stop('Camera test stopped.')")
            expect(page.locator("#camera-preview")).to_be_hidden()
            assert page.evaluate("window.ICFaceCamera.engine()==='unknown'&&window.ICFaceCamera.faceState()==='unknown'")
            # Real browser lifecycle, with frame callbacks deliberately held.
            page.evaluate("""()=>{window.__fixtureFrameCallback=HTMLVideoElement.prototype.requestVideoFrameCallback;HTMLVideoElement.prototype.requestVideoFrameCallback=function(){return 1}}""")
            page.locator("#camera-toggle").click()
            expect(page.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=16000)
            expect(page.locator("#camera-status")).to_contain_text("stopped updating",timeout=14000)
            expect(page.locator("#camera-toggle")).to_have_attribute("aria-pressed","false")
            page.evaluate("()=>{HTMLVideoElement.prototype.requestVideoFrameCallback=window.__fixtureFrameCallback}")
            page.locator("#camera-toggle").click()
            expect(page.locator("#camera-toggle")).to_have_attribute("aria-pressed","true",timeout=16000)
            page.evaluate("window.ICCamera.stop('Camera test stopped.')")
            assert not audio_requests,"audio model must never load before optional noise action"
            assert not external and not errors,(len(external),errors)
            print(json.dumps({"layouts":5,"lazy_load":True,"real_model":True,"blur":True,"filters":5,"truthful_status":True,"intensity":True,"camera_selection":True,"freeze_retry":True,"camera_released":True,"first_blur_ms":ready_ms,"external_requests":len(external),"browser_errors":len(errors)}),flush=True)
            browser.close()
        app.state.session_factory.kw['bind'].dispose()

if __name__=="__main__":main()
