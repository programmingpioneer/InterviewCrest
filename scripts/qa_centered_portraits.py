"""Isolated Live Room portrait QA; deterministic local voice fixtures, no calls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from uuid import uuid4
from urllib.parse import urlsplit
from unittest.mock import patch

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import create_engine

from app.connected_web import create_connected_app
from app.db.models import Base, Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

BASE = "https://testserver"
SIZES = [(320, 568), (360, 740), (390, 844), (398, 650), (430, 932),
         (768, 1024), (1024, 768), (1367, 598), (1366, 768), (1440, 900),
         (1920, 1080), (844, 390), (1024, 600)]
OUT = Path(gettempdir()) / "ic-centered-portraits"


def run():
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp, patch.dict("os.environ", {
        "IC_GUEST_TRIAL_LIMIT": "0", "IC_CLOUD_ACCESS_MODE": "login",
        "IC_BETA_ACCESS_CODE": "", "IC_GROQ_API_KEY": "",
        "IC_VOICE_ENABLED": "0",
    }):
        db = Path(tmp) / "portraits.sqlite"
        engine = create_engine("sqlite:///" + db.as_posix())
        Base.metadata.create_all(engine)
        engine.dispose()
        app = create_connected_app(db, BASE)
        app.state.guest_agents = None
        app.state.cloud_voice_provider = None
        with app.state.session_factory.begin() as session:
            session.add_all(Category(slug=k, name=v) for k, v in GUEST_ROLE_NAMES.items())
        try:
            with TestClient(app, base_url=BASE) as client, sync_playwright() as pw:
                client.get("/guest/setup")
                created = client.post(
                    "/api/v1/guest-interviews", headers={"Origin": BASE},
                    json={"attempt": str(uuid4()), "role": 1, "level": "entry",
                          "focus": "balanced", "live": False, "duration_seconds": 60},
                )
                assert created.status_code == 201, created.status_code
                room = created.json()["url"]
                sid = room.rsplit("/", 1)[-1]
                browser = pw.chromium.launch(channel="msedge", headless=True)
                try:
                    static = {}
                    failures, errors = [], []
                    for key, name in [("alex", "Mark"), ("maya", "Zira")]:
                        context = browser.new_context(
                            viewport={"width": 390, "height": 844},
                            reduced_motion="no-preference",
                        )
                        def fulfill(route):
                            u = urlsplit(route.request.url)
                            if u.hostname != "testserver":
                                return route.abort()
                            if u.path.startswith("/v2-static/") and u.path in static:
                                return route.fulfill(**static[u.path])
                            response = client.request(
                                route.request.method,
                                u.path + ("?" + u.query if u.query else ""),
                                headers={k: v for k, v in route.request.headers.items()
                                         if k != "cookie"},
                                content=route.request.post_data_buffer,
                                follow_redirects=False,
                            )
                            payload = dict(status=response.status_code, body=response.content,
                                           headers={k: v for k, v in response.headers.items()
                                           if k not in {"content-length", "content-encoding",
                                                        "transfer-encoding"}})
                            if u.path.startswith("/v2-static/") and response.status_code == 200:
                                static[u.path] = payload
                            route.fulfill(**payload)

                        context.route("**/*", fulfill)
                        pref = json.dumps({"voice": "qa:" + name, "voiceName": "Microsoft " + name, "rate": 1})
                        context.add_init_script(script=f"""
                        sessionStorage.setItem('ic:guest-audio:{sid}', {json.dumps(pref)});
                        Object.defineProperty(navigator,'deviceMemory',{{get:()=>2}}); // exercise the real low-device SVG rig
                        Object.defineProperty(speechSynthesis,'getVoices',{{value:()=>[
                          {{voiceURI:'qa:Mark',name:'Microsoft Mark',lang:'en-US',localService:true,default:true}},
                          {{voiceURI:'qa:Zira',name:'Microsoft Zira',lang:'en-US',localService:true,default:false}}
                        ]}});
                        try{{localStorage.setItem("ic:cookie-consent:v1",JSON.stringify({{version:1,choice:"essential",expires:Date.now()+86400000}}));sessionStorage.setItem("ic:guided-tour-dismissed:v1","1")}}catch{{}}
                        """)
                        page = context.new_page()
                        page.on("pageerror", lambda e: errors.append(str(e)))
                        page.goto(BASE + room)
                        expect(page.locator("[data-interviewer-name]")).to_have_text(name)
                        expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-identity", key)
                        expect(page.locator("[data-interviewer-avatar]")).to_have_attribute("data-avatar-mode", "fallback")
                        expect(page.locator("html[data-ic-page-boot],.ic-content-skeleton")).to_have_count(0,timeout=6000)
                        assert page.locator("#ai-call-tile [data-interviewer-avatar]").count() == 1
                        assert page.locator("#ai-call-tile [data-eye]").count() == 2
                        assert page.locator("#ai-call-tile [data-mouth]").count() == 1
                        for width, height in SIZES:
                            page.set_viewport_size({"width": width, "height": height})
                            page.evaluate("scrollTo({top:0,behavior:'instant'})")
                            page.wait_for_timeout(100)
                            result = page.locator("#ai-call-tile").evaluate("""el=>{
                                const c=el.querySelector('.ic-ai-center'), avatar=c.querySelector('[data-interviewer-avatar]'), label=el.querySelector('[data-interviewer-name]'),r=el.getBoundingClientRect(),a=avatar.getBoundingClientRect(),l=label.getBoundingClientRect(),dock=document.querySelector('.ic-call-dock').getBoundingClientRect();
                                return {orientation:getComputedStyle(c).flexDirection,align:getComputedStyle(c).textAlign,center:Math.abs(a.x+a.width/2-r.x-r.width/2),above:l.bottom<=a.top+1,balanced:(()=>{const v=document.querySelector('.ic-camera-viewport').getBoundingClientRect();return Math.abs(v.width-a.width)<=2&&Math.abs(v.height-a.height)<=2&&Math.abs(v.top-a.top)<=2})(),visible:a.left>=r.left&&a.right<=r.right+1&&a.top>=r.top&&a.bottom<=r.bottom+1,overflow:document.documentElement.scrollWidth>innerWidth+1,dock:!document.querySelector('.ic-call-dock').classList.contains('ic-dock-pinned')||(dock.top>=0&&dock.bottom<=innerHeight+1)} }""")
                            print("Portrait",name,width,height,result,flush=True)
                            if not (result["orientation"]=="column" and result["align"]=="center" and result["center"]<=2 and result["above"] and result["balanced"] and result["visible"] and not result["overflow"] and result["dock"]):
                                failures.append((name,width,height,result))
                        page.set_viewport_size({"width":390,"height":844})
                        portrait=page.locator("[data-interviewer-avatar]")
                        idle=portrait.locator("[data-mouth]").get_attribute("d")
                        # Exercise the actual audio clock renderer without playing a provider clip.
                        page.evaluate("""()=>{window.testAudio={paused:false,ended:false,currentTime:0};ICAvatar.play(testAudio,[[0,0,100],[120,2,350],[600,9,300]])}""")
                        expect(portrait).to_have_attribute("data-speaking","true")
                        page.evaluate("testAudio.currentTime=.25")
                        expect(portrait.locator("[data-mouth]")).not_to_have_attribute("d",idle)
                        speaking=portrait.locator("[data-mouth]").get_attribute("d")
                        assert speaking!=idle
                        if name=="Zira":
                            page.locator("#ai-call-tile").screenshot(path=str(OUT/"female-speaking-390.png"))
                        page.evaluate("ICAvatar.stop(testAudio)")
                        expect(portrait).to_have_attribute("data-speaking","false")
                        assert portrait.locator("[data-mouth]").get_attribute("d")==idle
                        page.locator("#ai-call-tile").screenshot(path=str(OUT/f"{key}-idle-390.png"))
                        page.set_viewport_size({"width":1366,"height":768})
                        page.locator("#ai-call-tile").screenshot(path=str(OUT/f"{key}-idle-desktop.png"))
                        page.emulate_media(reduced_motion="reduce")
                        page.evaluate("ICAvatar.cloudAmplitude(.06)")
                        expect(portrait).to_have_attribute("data-speaking","true")
                        page.evaluate("ICAvatar.stop()")
                        expect(portrait).to_have_attribute("data-speaking","false")
                        context.close()
                    print("Portrait findings",failures,flush=True)
                    assert not errors,errors
                    assert not failures,failures
                    print(f"PASS: {len(SIZES)*2} centered portrait layouts; male/female voice identity and audio-clock poses verified.",flush=True)
                finally:
                    browser.close()
        finally:
            app.state.engine.dispose()


if __name__ == "__main__":
    run()
