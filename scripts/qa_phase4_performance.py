"""Disposable Edge measurements against the real connected app and prior loading assets.

HTTP content lengths are actual server representation sizes. Playwright's local
route interception is not a network benchmark; no production latency is claimed.
"""
from pathlib import Path
from tempfile import gettempdir
from urllib.parse import urlsplit
import json
import subprocess
from playwright.sync_api import sync_playwright, expect
from PIL import Image, ImageChops
from tests import test_guest_security_readiness as fx

ROOT=Path(__file__).resolve().parents[1]
FILES={"stitch-loading.js","stitch-home-exact-fonts.css"}
BASELINE="86973ecff5dd76e54c3ec77ad57182caad257329"
OUT=Path(gettempdir())/"ic-phase4-perf"


def main():
    OUT.mkdir(exist_ok=True)
    baseline={name:subprocess.check_output(["git","show",BASELINE+":app/static/"+name],cwd=ROOT) for name in FILES}
    f=fx.GuestSecurityReadiness()
    f.setUp()
    try:
        sid,api=f.finish(text="I checked the recorded counts.")
        f.account(f.owner,"perf-qa")
        assert f.owner.post(api+"/claim",headers=fx.WRITE,json={}).status_code==200
        paths=("/", "/features", "/how-it-works", "/articles", "/help", "/guest/setup", "/guest/report/"+sid)
        ledger=[]
        errors=[]
        diffs=[]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True,args=["--disable-background-networking"])
            for before in (True,False):
                ctx=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce",has_touch=True)
                ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
                counters={"wire":0,"identity":0,"assets":0,"font_fresh":0}
                def route(r):
                    u=urlsplit(r.request.url)
                    if u.hostname!="testserver":return r.abort()
                    static=u.path.startswith("/v2-static/")
                    name=u.path.rsplit("/",1)[-1]
                    if static and before and name in baseline:
                        body=baseline[name]
                        counters["wire"]+=len(body)
                        counters["identity"]+=len(body)
                        counters["assets"]+=1
                        return r.fulfill(status=200,content_type="text/javascript" if name.endswith(".js") else "text/css",body=body)
                    headers={**r.request.headers,"accept-encoding":"identity" if before else "gzip"}
                    res=f.owner.request(r.request.method,u.path+("?" + u.query if u.query else ""),
                        headers=headers,content=r.request.post_data_buffer,follow_redirects=False)
                    if static and res.status_code==200:
                        counters["wire"]+=int(res.headers.get("content-length",len(res.content)))
                        counters["identity"]+=len(res.content)
                        counters["assets"]+=1
                        if name.endswith(".woff2") and "max-age=3600" in res.headers.get("cache-control",""):
                            counters["font_fresh"]+=1
                    if static and res.status_code>=400:errors.append((u.path,res.status_code))
                    r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
                ctx.route("**/*",route)
                page=ctx.new_page()
                page.on("pageerror",lambda e:errors.append(type(e).__name__))
                for path in paths:
                    counters.update(wire=0,identity=0,assets=0,font_fresh=0)
                    label="report" if path.endswith(sid) else path.strip("/").replace("/","-") or "home"
                    page.goto(fx.ORIGIN+path,wait_until="domcontentloaded")
                    page.evaluate("document.fonts.ready")
                    expect(page.locator("html[data-ic-page-boot],.ic-content-skeleton")).to_have_count(0,timeout=6000)
                    page.wait_for_load_state("load")
                    assert page.evaluate("document.fonts.status")== "loaded"
                    warm=page.evaluate("""async()=>{let calls=0;const original=Range.prototype.getClientRects;Range.prototype.getClientRects=function(){calls++;return original.call(this)};const start=performance.now();window.dispatchEvent(new Event('ic:public-mounted'));const elapsed=performance.now()-start;Range.prototype.getClientRects=original;await Promise.resolve();return {calls,elapsed:Math.round(elapsed*10)/10}}""")
                    expect(page.locator(".ic-content-skeleton")).to_have_count(0,timeout=6000)
                    row=dict(before=before,page=label,**counters,warm_ranges=warm["calls"],warm_ms=warm["elapsed"])
                    ledger.append(row)
                    for w,h in ((320,640),(390,844),(768,1024),(1440,900)):
                        page.set_viewport_size({"width":w,"height":h})
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(label,w)
                        if w in (390,1440) and label in ("home","features","help","guest-setup"):
                            page.evaluate("scrollTo(0,0)")
                            page.screenshot(path=str(OUT/f"{'before' if before else 'after'}-{label}-{w}.png"),animations="disabled",caret="hide")
                    page.set_viewport_size({"width":390,"height":844})
                    print("PAGE",json.dumps(row),flush=True)
                ctx.close()
            browser.close()
        for label in ("home","features","help","guest-setup"):
            for width in (390,1440):
                with Image.open(OUT/f"before-{label}-{width}.png") as a, Image.open(OUT/f"after-{label}-{width}.png") as b:
                    diff=ImageChops.difference(a.convert("RGB"),b.convert("RGB"))
                    fraction=sum(1 for pixel in diff.getdata() if any(pixel))/(a.width*a.height)
                    diffs.append({"page":label,"width":width,"changed_fraction":round(fraction,5)})
        old=sum(x["wire"] for x in ledger if x["before"])
        new=sum(x["wire"] for x in ledger if not x["before"])
        old_ranges=sum(x["warm_ranges"] for x in ledger if x["before"])
        new_ranges=sum(x["warm_ranges"] for x in ledger if not x["before"])
        summary={"asset_bytes_before":old,"asset_bytes_after":new,"warm_range_calls_before":old_ranges,"warm_range_calls_after":new_ranges,"layouts":len(ledger)*4,"screenshot_pairs":diffs,"errors":errors}
        (OUT/"measurements.json").write_text(json.dumps({"summary":summary,"pages":ledger},indent=2),encoding="utf-8")
        print("SUMMARY",json.dumps(summary),flush=True)
        assert old>new and old_ranges>new_ranges and new_ranges==0 and not errors
        assert all(x["changed_fraction"]<=.01 for x in diffs),diffs
    finally:
        f.doCleanups()


if __name__=="__main__":
    main()
