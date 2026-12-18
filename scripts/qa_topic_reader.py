"""Connected reader QA using synthetic published records in a disposable SQLite DB."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from playwright.sync_api import sync_playwright,expect
from test_published_learning import PublishedRetrievalTests,URL
from app.modules.learning.question_bank import withdraw_question

def main():
    fixture=PublishedRetrievalTests()
    fixture.setUp()
    try:
        with fixture.factory.begin() as db:
            first=fixture.create(db,"visible-first",prompt="Synthetic question one: explain a concept.",sample_answer="Literal <b>fixture</b>",example="LongToken"*150)
            for i in range(5):
                fixture.create(db,f"visible-{i}",prompt=f"Synthetic question {i+2}: explain a concept.",difficulty="intermediate" if i==4 else "beginner")
            fixture.create(db,"hidden-draft",state="draft",prompt="PRIVATE DRAFT MUST NOT APPEAR")
        with sync_playwright() as p:
            browser=p.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page(viewport={"width":390,"height":844},reduced_motion="reduce")
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            fail=False
            def bridge(r):
                if fail and "/questions?" in r.request.url:
                    r.fulfill(status=503,body="Unavailable");return
                response=fixture.client.get(r.request.url)
                r.fulfill(status=response.status_code,body=response.content,headers={k:v for k,v in response.headers.items() if k not in ("content-length","content-encoding")})
            page.route("https://testserver/**",bridge)
            path="https://testserver/learning-hub/software-engineering/encapsulation"
            page.goto(path)
            expect(page.locator(".reader-question")).to_have_count(5)
            expect(page.locator("#reader-status")).to_have_text("5 published questions on this page.")
            assert "PRIVATE DRAFT" not in page.locator("#question-list").inner_text()
            expect(page.locator(".answer-content").first).to_be_hidden()
            page.locator(".question-answer summary").first.click()
            expect(page.locator(".answer-content").first).to_be_visible()
            expect(page.locator(".answer-copy").first).to_have_text("Literal <b>fixture</b>")
            assert page.locator(".answer-copy b").count()==0
            page.locator(".question-sources summary").first.click()
            expect(page.locator(".question-sources a").first).to_be_visible()
            assert page.locator(".question-sources a").first.get_attribute("rel")=="noopener noreferrer"
            checks=0
            sizes=[(w,844) for w in (320,360,390,430,768,1024,1366,1440,1920)]+[(844,390),(1024,768)]
            def layout():
                w=page.viewport_size["width"]
                assert page.evaluate("document.documentElement.scrollWidth")<=w,(w,"overflow")
                assert page.evaluate("""() => [...document.querySelectorAll('#topic-reader button,#topic-reader select,#topic-reader summary,#topic-reader a')].filter(e=>e.getClientRects().length).every(e=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.height>=43})"""),(w,"controls")
                page.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)")
                assert page.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2"),(w,"vertical")
            for w,h in sizes:
                page.set_viewport_size({"width":w,"height":h});layout();checks+=1
            page.set_viewport_size({"width":390,"height":844})
            page.locator("#next-questions").click()
            expect(page.locator("#reader-page")).to_have_text("Page 2")
            expect(page.locator(".reader-question")).to_have_count(1)
            page.locator("#previous-questions").click()
            expect(page.locator(".reader-question")).to_have_count(5)
            page.locator("#question-difficulty").select_option("intermediate")
            expect(page.locator(".reader-question")).to_have_count(1)
            page.locator("#question-difficulty").select_option("advanced")
            expect(page.locator("#reader-status")).to_contain_text("No published questions at this difficulty")
            for w,h in sizes:
                page.set_viewport_size({"width":w,"height":h});layout();checks+=1
            fail=True
            page.locator("#refresh-questions").click()
            expect(page.locator("#reader-status")).to_contain_text("could not be loaded")
            for w,h in sizes:
                page.set_viewport_size({"width":w,"height":h});layout();checks+=1
            fail=False
            page.locator("#question-difficulty").select_option("")
            expect(page.locator(".reader-question")).to_have_count(5)
            with fixture.factory.begin() as db:withdraw_question(db,2,first,1)
            page.locator("#refresh-questions").click()
            expect(page.locator(".reader-question")).to_have_count(5)
            assert "Synthetic question one:" not in page.locator("#question-list").inner_text()
            page.goto("https://testserver/learning-hub/web-development/frontend")
            expect(page.locator("#reader-status")).to_contain_text("not been connected")
            assert not errors,errors
            print(f"CONNECTED TOPIC READER: {checks} viewport checks; disclosure, literal HTML safety, source links, pagination, filter, empty/error recovery, withdrawal refresh and unmapped state PASS; zero JS errors",flush=True)
            browser.close()
    finally:fixture.tearDown()
if __name__=="__main__":main()
