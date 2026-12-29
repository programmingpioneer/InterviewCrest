"""Responsive acceptance for expanded public legal/help/about/device content."""
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base

BASE="https://testserver"
PAGES={"/privacy":"#privacy", "/terms":"#terms", "/cookies":"#cookies",
       "/contact":"#contact", "/help":"#help-center", "/about":"#public-info .ic6",
       "/interview/permissions":"#device-guide", "/interview/devices":"#device-guide"}
SIZES=[(320,568),(360,740),(390,844),(398,650),(430,932),(768,1024),(844,390),
       (1024,768),(1366,768),(1440,900),(1920,1080)]
OUT=Path(gettempdir())/"ic-public-help-qa"; OUT.mkdir(exist_ok=True)

with TemporaryDirectory() as tmp:
    db=Path(tmp)/"qa.sqlite"
    engine=create_engine("sqlite:///"+db.as_posix())
    Base.metadata.create_all(engine)
    engine.dispose()
    app=create_connected_app(db,BASE)
    app.state.guest_agents=None
    client=TestClient(app, base_url=BASE)
    static={}
    def route(r):
        u=urlsplit(r.request.url)
        if u.hostname!="testserver": return r.abort()
        if u.path.startswith("/v2-static/") and u.path in static: return r.fulfill(**static[u.path])
        res=client.request(r.request.method,u.path+("?" +u.query if u.query else ""),
            headers={k:v for k,v in r.request.headers.items() if k!="cookie"},
            content=r.request.post_data_buffer, follow_redirects=False)
        payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items()
            if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
        if u.path.startswith("/v2-static/") and res.status_code==200: static[u.path]=payload
        r.fulfill(**payload)

    try:
        with sync_playwright() as pw:
            b=pw.chromium.launch(channel="msedge",headless=True)
            ctx=b.new_context(viewport={"width":1366,"height":768})
            ctx.route("**/*",route)
            ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            page=ctx.new_page()
            errors=[]; findings=[]; count=0
            page.on("pageerror",lambda e:errors.append(type(e).__name__))
            def ready():
                expect(page.locator("html[data-ic-page-boot],.ic-content-skeleton")).to_have_count(0,timeout=6000)
                page.evaluate("document.fonts.ready")
            for path,root in PAGES.items():
                page.goto(BASE+path); ready()
                expect(page.locator(root)).to_be_visible()
                for w,h in SIZES:
                    page.set_viewport_size({"width":w,"height":h})
                    page.evaluate("scrollTo({top:0,behavior:'instant'})")
                    m=page.evaluate("""()=>({width:document.documentElement.scrollWidth,main:document.querySelector('main')?.getBoundingClientRect().width,foot:document.querySelector('footer')?.getBoundingClientRect().bottom})""")
                    if m["width"]>w+1 or (m["main"] or 0)>w+1:
                        findings.append((path,w,h,m))
                    page.evaluate("scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'})")
                    if page.evaluate("document.querySelector('footer').getBoundingClientRect().bottom>innerHeight+12"):
                        findings.append((path,w,h,"footer unreachable"))
                    count+=1
                    if (w,h) in [(1366,768),(398,650)]:
                        page.evaluate("scrollTo({top:0,behavior:'instant'})")
                        # Full-page captures for the two new reading surfaces; viewport
                        # captures for the shared policy/help content.
                        page.screenshot(path=str(OUT/(path.strip("/").replace("/","-")+f"-{w}.png")),full_page=path in {"/interview/devices","/about"})
                print("Public layouts",path,len(SIZES),flush=True)
            page.set_viewport_size({"width":390,"height":844})
            page.goto(BASE+"/interview/permissions#voice-captions-help"); ready()
            expect(page.locator("#voice-captions-help")).to_be_visible()
            safari=page.locator("#browser-permissions details").nth(2)
            safari.locator("summary").click()
            expect(safari).to_have_attribute("open","")
            expect(safari.locator("a")).to_be_visible()
            assert page.locator("#device-still-stuck a[href='/guest/setup']").count()==1
            page.goto(BASE+"/help"); ready()
            page.locator("#faq-search").fill("Bluetooth")
            expect(page.locator("#faq-camera-permissions")).to_be_visible()
            page.locator("#faq-camera-permissions .faq-toggle").click()
            expect(page.locator("#answer-camera-permissions")).to_be_visible()
            expect(page.locator("#answer-camera-permissions a[href='/interview/permissions']")).to_be_visible()
            page.goto(BASE+"/contact"); ready()
            page.locator("#contact-name").fill("Synthetic QA")
            page.locator("#contact-email").fill("support-qa@example.com")
            page.locator("#contact-topic").select_option("device")
            page.locator("#contact-message").fill("Synthetic browser device troubleshooting.")
            page.locator("#contact-send").click()
            expect(page.locator("#contact-success-banner")).to_be_visible(timeout=6000)
            expect(page.locator("#contact-success-text")).to_contain_text("No automatic email confirmation")
            print("PUBLIC_HELP_QA",count,"layout checks; device accordions, FAQ search, saved support request",flush=True)
            print("FINDINGS",findings,"ERROR_TYPES",errors,flush=True)
            assert not findings,findings
            assert not errors,errors
            b.close()
    finally:
        client.close()
        app.state.engine.dispose()
