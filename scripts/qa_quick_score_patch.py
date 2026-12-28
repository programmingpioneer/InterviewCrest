from playwright.sync_api import sync_playwright,expect
base="http://localhost:8777"
sid="00000000000000000000000000000001"
path=base+"/guest/score/"+sid
def html(pending):
    return """<!doctype html><html><head><script src="/v2-static/feedback-dom.js" defer></script></head><body><main><div class="ic-score" id="guest-score" data-session="%s" data-pending="%s"><button id="tab-rewrite" aria-pressed="true">Improve</button><button id="tab-original" aria-pressed="false">Original</button><div id="panel-rewrite">Reference score %s</div><div id="panel-original" hidden>Exact transcript</div></div></main><script src="/v2-static/guest-score-ui.js" defer></script><script src="/v2-static/guest.js?v=stable-content-20261225-1" defer></script></body></html>"""%(sid,"true" if pending else "false","pending" if pending else "complete")
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="msedge",headless=True)
 p=b.new_page();n={"html":0}
 def reply(r):n["html"]+=1;r.fulfill(status=200,content_type="text/html",body=html(n["html"]==1))
 p.route(path,reply)
 p.route(base+"/api/v1/guest-interviews/"+sid,lambda r:r.fulfill(status=200,json={"reviewing":0,"waiting":False}))
 p.goto(path);p.evaluate("window.scoreRoot=document.getElementById('guest-score');window.focusButton=document.getElementById('tab-original')")
 p.locator("#tab-original").click()
 expect(p.locator("#panel-rewrite")).to_have_text("Reference score complete",timeout=10000)
 assert p.evaluate("window.scoreRoot===document.getElementById('guest-score')&&window.focusButton===document.getElementById('tab-original')")
 expect(p.locator("#tab-original")).to_be_focused();expect(p.locator("#panel-original")).to_be_visible()
 print("PASS Quick Score live update preserved tab, focus and unchanged nodes.")
 b.close()
