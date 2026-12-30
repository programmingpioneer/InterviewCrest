"""Verify report progress and all eleven sections through an actual browser.

Every answer, account and optional review is synthetic in a disposable DB.
No provider network calls; the review worker uses a mocked local adapter.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from app.db.models import GuestInterview
from app.modules.interviews import guest
from tests.test_report_review_progress import ReportProgressTests
from tests.test_guest_security_readiness import WRITE, ORIGIN


def main():
    fixture=ReportProgressTests()
    fixture.setUp()
    try:
        fixture.finish_two()
        with sync_playwright() as pw, ThreadPoolExecutor(max_workers=1) as worker:
            browser=pw.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}""")
            fault_once=True
            def route(r):
                nonlocal fault_once
                u=urlsplit(r.request.url)
                if fault_once and u.path==fixture.path and r.request.method=="GET":
                    fault_once=False
                    return r.fulfill(status=503,content_type="application/json",body='{}')
                if u.hostname!="testserver":return r.abort()
                res=fixture.client.request(r.request.method,u.path+("?"+u.query if u.query else ""),headers=r.request.headers,content=r.request.post_data_buffer,follow_redirects=False)
                r.fulfill(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding"}},body=res.content)
            page.route("**/*",route)
            base=ORIGIN+"/guest/"
            page.goto(base+"score/"+fixture.sid)
            expect(page.locator("#score-review-status")).to_contain_text("0 of 2 answers resolved")
            expect(page.locator(".ic-review-progress")).to_have_attribute("value","0")
            expect(page.locator("#score-review-status")).to_contain_text("Checking review status again",timeout=8000)
            expect(page.locator("#score-review-status")).to_contain_text("0 of 2 answers resolved",timeout=10000)
            expect(page.locator(".ic-review-progress")).to_have_attribute("value","0")
            # Reproduce a worker settling one answer unsuccessfully, while the second remains queued.
            with fixture.factory.begin() as db:
                item=db.get(GuestInterview,fixture.sid)
                state=guest.state_of(item)
                guest.finish_review(state["answers"][0],"fallback")
                item.state=guest.encoded(state)
                item.revision+=1
            expect(page.locator("#score-review-status")).to_contain_text("1 of 2 answers resolved",timeout=12000)
            expect(page.locator(".ic-review-progress")).to_have_attribute("value","1")
            expect(page.locator("#score-review-status")).to_contain_text("1 extra review unavailable")
            # A partial optional review is not an unsuccessful user action.
            expect(page.locator(".ic-toast-error")).to_have_count(0)
            page.locator(".ic-review-summary").screenshot(path=str(Path(tempfile.gettempdir())/"ic-v2-review-partial-390.png"))
            fixture.fixture.account(fixture.client,"report-progress-qa")
            assert fixture.client.post(fixture.path+"/claim",headers=WRITE,json={}).status_code==200
            page.goto(base+"report/"+fixture.sid+"#questions")
            expect(page.locator("#report-review-status")).to_contain_text("1 of 2 answers resolved")
            q=page.locator("#report-question-2")
            q.locator("[data-answer-tab=improve]").click()
            expect(q.locator("[data-answer-review]").first).to_contain_text("Extra review pending")
            worker.submit(fixture.recover).result(timeout=12)
            expect(page.locator("#report-review-status")).to_contain_text("2 of 2 answers resolved",timeout=12000)
            expect(page.locator("#panel-questions")).to_be_visible()
            expect(q.locator("[data-answer-panel=improve]")).to_be_visible()
            expect(q.locator("[data-answer-review]").first).to_contain_text("Extra review completed")
            expect(q.locator("[data-answer-panel=improve]")).to_contain_text("Explain the result.")
            assert fixture.agent.calls==[(1,True)],fixture.agent.calls
            assert fixture.fixture.outsider.get("/guest/report/"+fixture.sid).status_code==404
            tabs=page.locator("[data-category-tab]").evaluate_all("els=>els.map(e=>e.dataset.categoryTab)")
            assert len(tabs)==11,tabs
            checks=0
            for width,height in ((320,640),(390,844),(768,1024),(1440,900)):
                page.set_viewport_size({"width":width,"height":height})
                for tab in tabs:
                    if width<=720:
                        if page.locator("#report-sections-toggle").get_attribute("aria-expanded")!="true":page.locator("#report-sections-toggle").click()
                    page.locator(f"[data-category-tab={tab}]").click()
                    panel=page.locator(f"#panel-{tab}")
                    expect(panel).to_be_visible()
                    assert len(panel.inner_text().strip())>20,tab
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,tab)
                    checks+=1
                if width in (390,1440):
                    page.locator(".ic-review-summary").screenshot(path=str(Path(tempfile.gettempdir())/f"ic-v2-review-final-{width}.png"))
            page.goto(base+"score/"+fixture.sid+"?preview=1")
            expect(page.locator("#score-review-status")).to_contain_text("2 of 2 answers resolved")
            assert not errors,errors
            print(f"PASS: Quick Score pending/partial/final, claimed report live progress, selected answer preserved, {checks} report category checks, no overflow/errors, private owner boundary.")
            browser.close()
    finally:
        fixture.doCleanups()


if __name__=="__main__":
    main()
