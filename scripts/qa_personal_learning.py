"""Edge checks with disposable local sessions and synthetic content only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
from playwright.sync_api import sync_playwright, expect
from test_personal_learning import PersonalLearningTests, ORIGIN

HOST = "https://testserver"
SIZES = [(w,max(844,w+80)) for w in (320,360,390,430,768,1024,1366,1440,1920)]
SIZES += [(844,390),(1024,768),(1366,768)]

def main():
    case = PersonalLearningTests()
    case.setUp()
    try:
        case.login(3)
        with sync_playwright() as driver:
            browser = driver.chromium.launch(channel="msedge",headless=True)
            page = browser.new_page()
            errors = []
            page.on("pageerror",lambda error: errors.append(str(error)))
            def bridge(route):
                req = route.request
                response = case.client.request(req.method,req.url,content=req.post_data_buffer,
                    headers={**ORIGIN,"content-type":"application/json"},follow_redirects=False)
                route.fulfill(status=response.status_code,body=response.content,
                    headers={"content-type":response.headers.get("content-type","text/plain")})
            page.route(HOST+"/**",bridge)
            def layout():
                for w,h in SIZES:
                    page.set_viewport_size({"width":w,"height":h})
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"),(page.url,w)
                    bad = page.evaluate("""() => [...document.querySelectorAll(
                      '.personal a,.personal button,.study-actions button,.study-actions a,.hub-nav a'
                    )].filter(el=>el.getClientRects().length).filter(el=>{
                      const r=el.getBoundingClientRect();
                      return r.height<43 || r.left< -1 || r.right>innerWidth+1
                    }).map(el=>el.outerHTML)""")
                    assert not bad,(w,bad)
                    page.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)")
                    assert page.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2")
                page.set_viewport_size({"width":360,"height":800})
            page.goto(HOST+"/saved-questions")
            expect(page.locator("#personal-status")).to_contain_text("No saved")
            layout()
            page.goto(HOST+"/learning-hub/software-engineering/encapsulation")
            save = page.get_by_role("button",name="Save question",exact=True)
            expect(save).to_be_visible()
            layout()
            save.press("Enter")
            expect(page.get_by_role("button",name="Saved",exact=True)).to_be_visible()
            page.get_by_role("button",name="Mark as studied").click()
            expect(page.get_by_role("button",name="Studied",exact=True)).to_be_visible()
            page.locator(".study-actions a[href='/my-progress']").click()
            expect(page.locator("#personal-status")).to_contain_text("1 of 1")
            layout()
            page.locator(".hub-nav a[href='/saved-questions']").click()
            expect(page.locator(".study-row")).to_have_count(1)
            layout()
            page.get_by_role("button",name="Remove").click()
            expect(page.locator("#personal-status")).to_contain_text("No saved")
            page.reload()
            expect(page.locator("#personal-status")).to_contain_text("No saved")
            assert not errors,errors
            print("PASS",4*len(SIZES),"layouts; save/study/progress/remove/reload; no page errors")
            browser.close()
    finally:
        case.doCleanups()

if __name__=="__main__":
    main()
