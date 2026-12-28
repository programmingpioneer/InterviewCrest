"""Whole-site visual refinement contracts; safe read-only preview."""
from playwright.sync_api import sync_playwright
BASE="http://localhost:8777"
failures=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True,chromium_sandbox=True)
    page=browser.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
    def check(route, selector, fn, title):
        page.goto(BASE+route)
        page.evaluate("document.fonts.ready")
        actual=page.locator(selector).first.evaluate(fn)
        if not actual:failures.append(title)
    check("/privacy","#legal-tabs","e=>e.getBoundingClientRect().height<=68","Compact horizontal privacy/terms tabs")
    check("/terms","body>footer","e=>getComputedStyle(e).backgroundColor==='rgb(24, 28, 31)' && e.getBoundingClientRect().height<=570","Compact consistent mobile footer")
    check("/forgot-password","main#main","e=>getComputedStyle(e).backgroundColor==='rgb(255, 255, 255)' && document.documentElement.scrollHeight<=innerHeight+2","Recovery card fits ordinary phone viewport")
    check("/reset-password","main#main button[type=submit]","e=>parseFloat(getComputedStyle(e).borderRadius)>=30","Recovery action matches sign-in")
    check("/register","#connected-register input#name","e=>e.getBoundingClientRect().height>=44","Registration accessible field height")
    check("/guest/setup",".ic-duration-grid small","e=>parseFloat(getComputedStyle(e).fontSize)>=13","Readable duration descriptions")
    check("/guest/setup",".ic-duration-grid","e=>getComputedStyle(e).gridTemplateColumns.split(' ').length===1","Mobile duration choices use full-width rows")
    check("/features",".g-reader ol","e=>getComputedStyle(e).display==='grid' && getComputedStyle(e).listStyleType==='none'","Features structured workflow")
    check("/live-interview",".g-reader li","e=>e.getBoundingClientRect().height>=52","Voice workflow readable rows")
    check("/"," .ic-pro-facts","e=>e.textContent.includes('total speaking time')","Clear interview duration wording")
    browser.close()
print("Focused UI contracts:",10-len(failures),"/ 10")
for issue in failures: print("FAIL",issue)
assert not failures, failures
