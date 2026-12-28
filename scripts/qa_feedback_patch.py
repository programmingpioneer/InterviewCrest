from playwright.sync_api import sync_playwright,expect
base="http://localhost:8777"
path=base+"/guest/report/00000000000000000000000000000001"
def html(pending):
    return """<!doctype html><html><head><script src="/v2-static/feedback-dom.js" defer></script></head><body><header id="nav">Test nav</header><main><div class="ic-full-report" data-report-session="00000000000000000000000000000001" data-pending="%s"><p id="result">Review %s</p><details data-report-question><summary>Question 1</summary><button data-report-tab="transcript" aria-pressed="true">Transcript</button><button data-report-tab="improve" aria-pressed="false">Improve</button><div data-report-panel="transcript">Saved transcript</div><div data-report-panel="improve" hidden><p id="tip">%s</p></div></details></div></main><script src="/v2-static/guest-full-report-ui.js" defer></script></body></html>"""%("true" if pending else "false","pending" if pending else "complete","Syncing" if pending else "Explain your reasoning.")
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True)
    p=b.new_page();n={"html":0}
    def send(r):
        n["html"]+=1;r.fulfill(status=200,content_type="text/html",body=html(n["html"]==1))
    p.route(path,send)
    p.route(base+"/api/v1/guest-interviews/00000000000000000000000000000001",lambda r:r.fulfill(status=200,json={"reviewing":0,"waiting":False}))
    p.goto(path)
    p.evaluate("window.rootBefore=document.querySelector('.ic-full-report');window.controlBefore=document.querySelector('[data-report-tab=improve]')")
    p.locator("[data-report-question] summary").click()
    p.locator("[data-report-tab=improve]").click()
    expect(p.locator("details[data-report-question]")).to_have_attribute("open","")
    expect(p.locator("#tip")).to_have_text("Explain your reasoning.",timeout=10000)
    assert p.evaluate("window.rootBefore===document.querySelector('.ic-full-report') && window.controlBefore===document.querySelector('[data-report-tab=improve]')"),"Report sync replaced the entire report and controls"
    expect(p.locator("[data-report-tab=improve]")).to_be_focused()
    expect(p.locator("[data-report-tab=improve]")).to_have_attribute("aria-pressed","true")
    expect(p.locator("[data-report-panel=improve]")).to_be_visible()
    expect(p.locator("details[data-report-question]")).to_have_attribute("open","")
    print("PASS report sync preserved root, open question, selected tab, keyboard focus and updated actual feedback")
    b.close()
