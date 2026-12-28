"""Offline evaluation UI QA using disposable data and real connected routes."""
import asyncio
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tests"))
from test_adaptive_api import AdaptiveAPITests
from playwright.sync_api import sync_playwright,expect
from sqlalchemy import select
from app.db.models import AIQuestionJob
from app.integrations.ai_provider import AIGateway
from app.modules.interviews.ai_worker import QuestionWorker
from app.modules.evaluation.worker import EvaluationWorker

def main():
    case=AdaptiveAPITests()
    case.setUp()
    try:
        with sync_playwright() as p, ThreadPoolExecutor(max_workers=1) as pool:
            browser=p.chromium.launch(channel="msedge",headless=True)
            context=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
            context.add_cookies([{"name":"ic_session","value":case.a,"url":"https://testserver","secure":True,"httpOnly":True}])
            page=context.new_page()
            errors=[];broken=[False]
            page.on("pageerror",lambda error:errors.append(str(error)))
            def serve(route):
                q=route.request
                if broken[0] and q.url.endswith("/evaluation"):
                    route.fulfill(status=503,body="Unavailable")
                    return
                case.client.cookies.clear()
                r=case.client.request(q.method,q.url,headers={k:v for k,v in q.headers.items() if k not in ("host","content-length","accept-encoding")},content=q.post_data_buffer,follow_redirects=False)
                route.fulfill(status=r.status_code,headers={k:v for k,v in r.headers.items() if k not in ("content-length","content-encoding","transfer-encoding")},body=r.content)
            context.route("https://testserver/**",serve)
            class QuestionFixture:
                async def generate(self,request):
                    return json.dumps({"question":"Explain example "+str(len(request["context"]["turns"]))+"."})
            def question(sid,seq):
                async def run():
                    with case.app.state.session_factory() as db:
                        jid=db.scalar(select(AIQuestionJob.id).where(AIQuestionJob.session_id==sid,AIQuestionJob.sequence==seq))
                    return await QuestionWorker(case.app.state.session_factory,AIGateway(QuestionFixture()),provider="fixture",model="offline",daily_units=32).run(jid)
                return pool.submit(lambda:asyncio.run(run())).result(timeout=20)
            def evaluate(sid,provider,timeout=15):
                async def run():
                    return await EvaluationWorker(case.app.state.session_factory,AIGateway(provider,timeout=timeout),provider="fixture",model="offline",daily_units=32).run(sid)
                return pool.submit(lambda:asyncio.run(run()))
            checks=0
            def sizes():
                nonlocal checks
                for w in (320,360,390,430,768,1024,1366,1440,1920):
                    page.set_viewport_size({"width":w,"height":844})
                    assert page.evaluate("document.documentElement.scrollWidth")<=w,(page.url,w)
                    checks+=1
                page.set_viewport_size({"width":390,"height":844})
            def complete():
                page.goto("https://testserver/interview/setup")
                expect(page.get_by_role("radio",name="Engineering")).to_be_checked()
                # The offline worker fixture is no longer exposed in candidate setup.
                sid=page.evaluate("""async data=>{
                  const r=await fetch("/api/v1/adaptive-interviews",{method:"POST",
                    headers:{"Content-Type":"application/json","Idempotency-Key":crypto.randomUUID()},
                    body:JSON.stringify(data)});
                  if(!r.ok)throw Error("Fixture setup "+r.status);
                  return (await r.json()).id;
                }""",case.data)
                page.goto("https://testserver/interview/room/"+str(sid))
                expect(page.locator("#room-status")).to_contain_text("Question queued")
                sid=int(page.url.rsplit("/",1)[-1])
                for seq in (0,2,4):
                    assert question(sid,seq)=="published"
                    page.locator("#refresh-question").click()
                    expect(page.locator("#question-text")).to_have_text(f"Explain example {seq}.")
                    page.locator("#answer").fill(f"Example response {seq} <b>literal</b>")
                    page.locator("#answer-form button[type=submit]").click()
                    expect(page.locator("#question-progress-label")).to_have_text(f"{seq//2+1} of 3 answered")
                page.locator("#review-link").click()
                expect(page.locator("#report-status")).to_contain_text("Evaluation is queued")
                expect(page.locator("#report-source")).to_contain_text("OFFLINE TEST REPORT")
                expect(page.locator("#report-content")).to_be_hidden()
                return sid
            sid=complete();sizes()
            entered,release=Event(),Event()
            class FeedbackFixture:
                async def generate(self,request):
                    entered.set()
                    await asyncio.to_thread(release.wait,10)
                    return json.dumps({"rubric":"general-practice-v1","overall":72,"communication":68,"technical":None,
                        "strengths":["Clear example"],"improvements":["Structure examples and explain testing"],"next_steps":["Practice examples"],
                        "answers":[{"sequence":i,"evidence":request["context"]["turns"][i]["content"],"feedback":"Add detail <b>literal</b>"} for i in (1,3,5)]})
            future=evaluate(sid,FeedbackFixture())
            try:
                assert entered.wait(5)
                page.locator("#retry-report").click()
                expect(page.locator("#report-status")).to_contain_text("Local evaluation is in progress")
                sizes()
            finally:release.set()
            assert future.result(timeout=20)=="completed"
            page.locator("#retry-report").click()
            expect(page.locator("#overall-score")).to_have_text("72 / 100")
            expect(page.locator("#communication-score")).to_have_text("68 / 100")
            expect(page.locator("#answer-feedback article")).to_have_count(3)
            expect(page.locator("#answer-feedback")).to_contain_text("<b>literal</b>")
            expect(page.locator("#answer-feedback b")).to_have_count(0)
            expect(page.locator("#recommended-guides a")).to_have_count(2)
            sizes();page.reload()
            expect(page.locator("#overall-score")).to_have_text("72 / 100")
            broken[0]=True;page.reload()
            expect(page.locator("#report-status")).to_contain_text("Unable to load evaluation")
            expect(page.locator("#report-content")).to_be_hidden()
            sizes();broken[0]=False
            page.locator("#retry-report").click()
            expect(page.locator("#overall-score")).to_have_text("72 / 100")
            page.locator("#recommended-guides a").first.click()
            expect(page.locator("#star-method")).to_be_focused()
            assert page.locator("#star-method").evaluate("el=>el.closest('article').querySelector('details').open")
            sizes()
            page.get_by_role("link",name="View Sample Topic",exact=True).click()
            page.get_by_role("link",name="Start topic interview",exact=True).click()
            page.wait_for_url("**/interview/setup?topic=software-engineering/encapsulation")
            print("QUEUED, RUNNING, COMPLETED, NETWORK RECOVERY, GUIDE LINK AND NEXT PRACTICE PASS",flush=True)
            sid=complete()
            class Invalid:
                async def generate(self,request):return "not json"
            assert evaluate(sid,Invalid()).result(timeout=20)=="failed"
            page.locator("#retry-report").click()
            expect(page.locator("#report-status")).to_contain_text("Evaluation failed")
            expect(page.locator("#report-content")).to_be_hidden();sizes()
            page.reload();expect(page.locator("#report-status")).to_contain_text("Evaluation failed")
            page.get_by_role("link",name="Open saved session").click()
            expect(page.locator("#transcript")).to_contain_text("Example response 4")
            sid=complete()
            class Slow:
                async def generate(self,request):await asyncio.sleep(10)
            assert evaluate(sid,Slow(),timeout=.01).result(timeout=20)=="uncertain"
            page.locator("#retry-report").click()
            expect(page.locator("#report-status")).to_contain_text("Evaluation outcome is uncertain")
            expect(page.locator("#report-content")).to_be_hidden();sizes()
            assert not errors,errors
            print(f"FAILED, UNCERTAIN, SAVED ANSWERS, {checks} WIDTH CHECKS AND ZERO JS PAGE ERRORS PASS",flush=True)
            browser.close()
    finally:case.tearDown()
if __name__=="__main__":main()
