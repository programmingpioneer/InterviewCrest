"""Read-only browser geometry check on active staging Home; mocked navbar only."""
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:8778"
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True)
    p=b.new_page(viewport={"width":1366,"height":768})
    held=[]
    p.route("**/api/v1/auth/navbar",lambda r:held.append(r))
    for width,height in ((1366,768),(390,844)):
        p.set_viewport_size({"width":width,"height":height})
        p.goto(BASE+"/",wait_until="domcontentloaded")
        pending=p.locator("[data-account-checking]:visible")
        expect(pending).to_have_count(1)
        p.wait_for_function("document.querySelector('[data-shared-navbar]').dataset.accountState==='pending'")
        rect=pending.locator("span").bounding_box()
        assert rect["width"]==44 and rect["height"]==44,(width,rect)
        before=pending.bounding_box()
        expect(p.locator("[data-ic-session-link]:visible")).to_have_count(0)
        for _ in range(60):
            if held:break
            p.wait_for_timeout(50)
        assert held
        held.pop(0).fulfill(status=200,json={"authenticated":True,"name":"QA Candidate","email":"qa@example.com"})
        avatar=p.locator("[data-account-toggle]:visible")
        expect(avatar).to_have_text("QC")
        after=avatar.bounding_box()
        assert abs(before["x"]-after["x"])<=2,(width,before,after)
        assert abs(before["y"]-after["y"])<=2,(width,before,after)
    b.close()
    print("PASS: pending/verified round geometry on desktop and mobile, no guest CTA flash")
