from playwright.sync_api import sync_playwright,expect
from app.seo import public_paths
from pathlib import Path
import json
BASE="http://localhost:8777"
widths=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]
out=Path.home()/"Downloads"/"InterviewCrest-Smooth-UI-2026-12-25";out.mkdir(exist_ok=True)
errors=[];failures=[];counts=0;unlabelled=[]
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True)
    page=b.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
    page.on("pageerror",lambda error:errors.append(str(error)[:180]))
    page.on("response",lambda r:errors.append(f"{r.status} {r.url.split('?')[0]}") if r.status>=400 and "/v2-static/" in r.url else None)
    page.goto(BASE+"/");page.evaluate("window.savedNav=document.querySelector('[data-shared-navbar]'); window.navSentinel=1")
    ordered=["/"]+[r for r in public_paths() if r!="/"]
    for route in ordered:
        if page.url!=BASE+route:
            page.evaluate("""path=>{const a=document.createElement('a');a.href=path;document.body.append(a);a.click();a.remove()}""",route)
            page.wait_for_url(BASE+route);page.locator("html[data-ic-loading]").wait_for(state="detached")
        assert page.evaluate("window.navSentinel===1 && window.savedNav===document.querySelector('[data-shared-navbar]')"),route
        assert page.locator('link[rel=canonical]').count()==1,route
        assert page.locator('meta[name=description]').count()==1,route
        assert page.locator('main').count()==1,route
        for w,h in widths:
            page.set_viewport_size({"width":w,"height":h});page.evaluate("document.fonts.ready")
            result=page.evaluate("""()=>{const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden';const controls=[...document.querySelectorAll('a,button,input,select,textarea,summary')].filter(visible);return {overflow:document.documentElement.scrollWidth-innerWidth,clipped:controls.filter(e=>{let r=e.getBoundingClientRect();return r.left<-2||r.right>innerWidth+2}).map(e=>e.id||e.textContent.trim().slice(0,36)),unlabelled:controls.filter(e=>e.tagName==='BUTTON'&&!e.textContent.trim()&&!e.getAttribute('aria-label')&&!e.getAttribute('aria-labelledby')&&!e.getAttribute('title')).map(e=>e.id||e.className)}}""")
            if result["overflow"]>1 or result["clipped"]:failures.append([route,w,h,result])
            if result["unlabelled"] and w==390:unlabelled.append([route,result["unlabelled"]])
            counts+=1
            if w in (390,1440) and route in ("/","/articles","/articles/caching","/how-it-works","/help","/privacy"):page.screenshot(path=out/("public-"+(route.strip("/").replace("/","-") or "home")+f"-{w}.png"),full_page=True,animations="disabled")
        page.set_viewport_size({"width":1440,"height":900})
    # Rapid navigation: delay previous response and ensure the latest destination wins.
    page.route("**/features",lambda r: (r.continue_()))
    page.evaluate("""()=>{for(const path of ['/features','/help']){const a=document.createElement('a');a.href=path;document.body.append(a);a.click();a.remove()}}""")
    page.wait_for_url(BASE+"/help");page.locator("html[data-ic-loading]").wait_for(state="detached")
    assert page.evaluate("window.savedNav===document.querySelector('[data-shared-navbar]')")
    expect(page.locator("#faq-search")).to_be_visible()
    page.set_viewport_size({"width":390,"height":844})
    page.locator("#ic-shared-toggle").click();page.locator('#ic-shared-menu a[href="/articles"]').click()
    page.wait_for_url(BASE+"/articles");page.locator("html[data-ic-loading]").wait_for(state="detached")
    expect(page.locator("#ic-shared-menu")).to_be_hidden()
    expect(page.locator("#article-search")).to_be_visible()
    assert page.evaluate("window.savedNav===document.querySelector('[data-shared-navbar]')")
    page.locator('[data-shared-navbar] a[href="/guest/setup"]:visible').first.click()
    page.wait_for_url("**/guest/setup")
    assert page.evaluate("window.navSentinel===undefined"),"Stateful setup should use a fresh document"
    expect(page.locator("#guest-role-search")).to_be_visible()
    report={"pages":len(ordered),"layouts":counts,"overflow_or_clipped":failures,"unlabelled_buttons":unlabelled,"errors":errors}
    (out/"public-navigation-and-layouts.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=True)[:2500],flush=True)
    assert not failures and not errors
    b.close()
