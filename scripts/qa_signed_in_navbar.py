"""Local-only browser regression for guest and verified navbar states."""
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect

BASE="http://localhost:8777"
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True)
    ctx=browser.new_context(viewport={"width":1440,"height":900},reduced_motion="reduce")
    p=ctx.new_page()
    errors=[]
    p.on("pageerror",lambda e:errors.append(str(e)))
    email="navbar-qa-"+uuid4().hex[:10]+"@example.com"
    password=uuid4().hex+"Aa1!QaSynthetic"
    header=p.locator("[data-shared-navbar]")
    cta=header.get_by_role("link",name="Get Started",exact=True)
    avatar=header.locator("[data-account-toggle]:visible")
    def state(signed):
        payload=ctx.request.get(BASE+"/api/v1/auth/navbar")
        assert payload.ok and payload.headers["cache-control"]=="no-store"
        assert payload.json()["authenticated"] is signed
        if signed:
            expect(avatar).to_have_text("NQ")
            expect(cta).to_have_count(0,timeout=3000)
            expect(header.get_by_role("link",name="Sign In",exact=True)).to_have_count(0)
        else:
            expect(cta).to_be_visible()
            expect(avatar).to_have_count(0)
    p.goto(BASE+"/")
    state(False)
    p.goto(BASE+"/register")
    f=p.locator("#connected-register")
    f.locator("[name=name]").fill("Navbar QA")
    f.locator("[name=email]").fill(email)
    f.locator("[name=password]").fill(password)
    f.locator("#agree-terms").check()
    f.locator("button[type=submit]").click()
    p.wait_for_url("**/verify-email")
    p.locator("#connected-verify button[type=submit]").click()
    p.wait_for_url("**/login")
    f=p.locator("#connected-login")
    f.locator("input[type=email]").fill(email)
    f.locator("input[type=password]").fill(password)
    f.locator("button[type=submit]").click()
    p.wait_for_url("**/guest/history")
    state(True)
    checks=0
    for route in ["/","/articles","/help","/guest/setup","/profile","/guest/history","/my-progress","/settings"]:
        p.goto(BASE+route)
        for w,h in [(320,568),(390,844),(768,1024),(1024,768),(1440,900),(844,390)]:
            p.set_viewport_size({"width":w,"height":h})
            state(True)
            avatar.click()
            popup=header.locator(".ic-account-menu:visible")
            expect(popup.locator("[data-account-email]")).to_have_text(email)
            assert popup.locator("nav a").count()==4
            rect=popup.bounding_box()
            assert rect["x"]>=0 and rect["x"]+rect["width"]<=w+1,(route,w,rect)
            p.keyboard.press("Escape")
            expect(popup).to_have_count(0)
            checks+=1
    p.goto(BASE+"/")
    state(True)
    p.set_viewport_size({"width":1440,"height":900})
    p.evaluate("window.qaHeader=document.querySelector('[data-shared-navbar]')")
    p.locator(".ic-shared-desktop nav a[href='/articles']").click()
    p.wait_for_url("**/articles")
    p.locator("html[data-ic-loading]").wait_for(state="detached")
    state(True)
    assert p.evaluate("window.qaHeader===document.querySelector('[data-shared-navbar]')")
    avatar.click()
    header.locator(".ic-account-menu:visible").get_by_role("button",name="Sign Out").click()
    p.wait_for_url("**/login")
    state(False)
    p.goto(BASE+"/")
    state(False)
    p.set_viewport_size({"width":390,"height":844})
    state(False)
    assert not errors,errors
    browser.close()
    print("PASS: verified login, signed-in navbar and account dropdown, public partial navigation, guest logout; "+str(checks)+" layouts",flush=True)
