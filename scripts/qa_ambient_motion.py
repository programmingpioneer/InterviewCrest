"""Focused browser check of public ambient decor (local preview, no writes)."""
from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import os

BASE="http://localhost:8777"
OUT=Path(os.environ["TEMP"])/"ic-ambient-motion-qa"
OUT.mkdir(exist_ok=True)
SIZES=[(320,640),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]
ROUTES=["/","/features","/role-tracks","/feedback","/articles","/articles/star","/help","/cookies","/guest/setup","/login","/register","/forgot-password"]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",headless=True,args=["--disable-background-networking"])
    ctx=b.new_context(viewport={"width":1366,"height":768})
    ctx.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}""")
    p=ctx.new_page()
    p.goto(BASE+"/")
    grid=p.locator(".ic-motion-grid")
    expect(grid).to_have_attribute("data-motion-grid-active","true")
    assert grid.locator("i").count()==0, "Filled square tiles must be removed"
    assert grid.evaluate("e=>getComputedStyle(e,'::before').animationName")=="ic-grid-flow"
    assert grid.evaluate("e=>getComputedStyle(e).pointerEvents")=="none"
    p.mouse.move(150,180);p.wait_for_timeout(180)
    a=p.locator(".ic-pointer-glow").evaluate("e=>e.style.transform")
    p.mouse.move(580,230);p.wait_for_timeout(180)
    v=p.locator(".ic-pointer-glow").evaluate("e=>e.style.transform")
    assert a and v and a!=v, (a,v)
    count=0
    for route in ROUTES:
        assert p.goto(BASE+route).status==200, route
        expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=7000)
        main=p.locator("main").first
        expect(main).to_have_class(__import__("re").compile(r"ic-ambient-surface"))
        assert main.evaluate("e=>getComputedStyle(e).backgroundImage")!="none",route
        for w,h in SIZES:
            p.set_viewport_size({"width":w,"height":h})
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(route,w,h)
            count+=1
        p.set_viewport_size({"width":1366,"height":768})
    p.goto(BASE+"/");p.wait_for_timeout(300)
    p.screenshot(path=str(OUT/"home-desktop.png"))
    p.locator("#capabilities").scroll_into_view_if_needed()
    expect(grid).to_have_attribute("data-motion-grid-active","false")
    assert grid.evaluate("e=>getComputedStyle(e,'::before').animationPlayState")=="paused"
    p.set_viewport_size({"width":390,"height":844});p.goto(BASE+"/")
    expect(p.locator(".ic-content-skeleton")).to_have_count(0,timeout=7000)
    p.evaluate("document.fonts.ready")
    p.screenshot(path=str(OUT/"home-mobile.png"))
    p.emulate_media(reduced_motion="reduce")
    assert grid.evaluate("e=>getComputedStyle(e,'::before').animationName")=="none"
    assert p.locator(".ic-pointer-glow").get_attribute("data-visible")=="false"
    b.close()
    print("PASS",count,"viewport checks, continuous grid, cursor, offscreen and reduced motion")
