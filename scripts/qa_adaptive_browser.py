"""Optional Edge QA, using only disposable local fixture data.
Run with project venv and Playwright installed; no network provider.
"""
import asyncio
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tests"))
from test_adaptive_api import AdaptiveAPITests
from playwright.sync_api import sync_playwright,expect
from sqlalchemy import select
from app.db.models import AIQuestionJob
from app.integrations.ai_provider import AIGateway
from app.modules.interviews.ai_worker import QuestionWorker

def main():
    case=AdaptiveAPITests()
    case.setUp()
    try:
        with sync_playwright() as p, ThreadPoolExecutor(max_workers=1) as pool:
            browser=p.chromium.launch(channel="msedge",headless=True,args=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
            context=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
            context.add_cookies([{"name":"ic_session","value":case.a,"url":"https://testserver","secure":True,"httpOnly":True}])
            page=context.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            def serve(route):
                q=route.request
                case.client.cookies.clear()
                r=case.client.request(q.method,q.url,headers={k:v for k,v in q.headers.items() if k not in ("host","content-length","accept-encoding")},content=q.post_data_buffer,follow_redirects=False)
                route.fulfill(status=r.status_code,headers={k:v for k,v in r.headers.items() if k not in ("content-length","content-encoding","transfer-encoding")},body=r.content)
            context.route("https://testserver/**",serve)
            class Fixture:
                async def generate(self,request):
                    return json.dumps({"question":"Explain example "+str(len(request["context"]["turns"]))+"."})
            def process(sid,seq,provider=None):
                def run():
                    with case.app.state.session_factory() as db:
                        jid=db.scalar(select(AIQuestionJob.id).where(AIQuestionJob.session_id==sid,AIQuestionJob.sequence==seq))
                    return asyncio.run(QuestionWorker(case.app.state.session_factory,AIGateway(provider or Fixture()),provider="fixture",model="offline").run(jid))
                return pool.submit(run).result(timeout=20)
            widths=(320,360,390,430,768,1024,1366,1440,1920)
            checks=0
            def sizes():
                nonlocal checks
                for w in widths:
                    page.set_viewport_size({"width":w,"height":844})
                    assert page.evaluate("document.documentElement.scrollWidth")<=w,(page.url,w)
                    checks+=1
                page.set_viewport_size({"width":390,"height":844})
            def create():
                page.goto("https://testserver/interview/setup")
                expect(page.get_by_role("radio",name="Engineering")).to_be_checked()
                page.locator("#camera-toggle").click()
                expect(page.locator("#camera-preview")).to_be_visible(timeout=12000)
                expect(page.locator("#camera-coaching")).to_be_visible()
                page.locator("#camera-guide-toggle").click()
                expect(page.locator(".camera-guide")).to_be_hidden()
                page.locator("#camera-guide-toggle").click()
                expect(page.locator(".camera-guide")).to_be_visible()
                page.locator("#camera-check").click()
                expect(page.locator("#camera-light")).to_contain_text("Scene",timeout=12000)
                page.locator("#mic-toggle").click()
                expect(page.locator("#mic-toggle")).to_have_text("Stop mic test",timeout=12000)
                page.locator("#mic-toggle").click()
                assert page.locator("#mic-level").evaluate("el=>el.value")==0
                sizes()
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
                expect(page.locator("#answer")).to_be_disabled()
                return int(page.url.rsplit("/",1)[-1])
            sid=create()
            sizes()
            page.locator("#call-start").click()
            expect(page.locator("#call-start")).to_have_text("Pause call")
            expect(page.locator("#timer")).not_to_have_text("00:00",timeout=4000)
            page.locator("#call-start").click()
            expect(page.locator("#call-start")).to_have_text("Resume call")
            expect(page.locator(".call-stage")).to_have_attribute("data-audio-suspended","true")
            frozen=page.locator("#timer").inner_text()
            page.wait_for_timeout(1100)
            assert page.locator("#timer").inner_text()==frozen
            page.locator("#call-start").click()
            expect(page.locator(".call-stage")).to_have_attribute("data-audio-suspended","false")
            page.locator("#call-end").click()
            expect(page.locator("#call-status")).to_contain_text("Voice call ended")
            expect(page.locator("#call-start")).to_have_text("Start call")
            page.locator("#call-start").click()
            expect(page.locator(".call-stage")).to_have_attribute("data-call-state","active")
            print("LOCAL CALL START, TIMER, PAUSE, RESUME, END AND RESTART PASS",flush=True)

            for seq in (0,2,4):
                assert process(sid,seq)=="published"
                page.locator("#refresh-question").click()
                expect(page.locator("#question-text")).to_have_text(f"Explain example {seq}.")
                expect(page.locator("#answer")).to_be_enabled()
                if seq==0:
                    sizes()
                    expect(page.locator("#studio-state")).to_have_text("Your turn")
                    page.locator("#camera-toggle").click()
                    expect(page.locator("#camera-preview")).to_be_visible(timeout=12000)
                    expect(page.locator("#camera-check")).to_have_count(0)
                    expect(page.locator("#mic-toggle")).to_have_count(0)
                    sizes()
                    for w,h in ((844,390),(1024,768)):
                        page.set_viewport_size({"width":w,"height":h})
                        assert page.evaluate("document.documentElement.scrollWidth")<=w
                        checks+=1
                    page.set_viewport_size({"width":390,"height":844})
                    page.locator("#call-start").click()
                    expect(page.locator("#camera-preview")).to_be_hidden()
                    page.locator("#call-start").click()
                    page.locator("#camera-toggle").click()
                    expect(page.locator("#camera-preview")).to_be_visible(timeout=12000)
                    page.locator("#camera-toggle").click()
                    expect(page.locator("#camera-preview")).to_be_hidden()
                    expect(page.locator("#camera-coaching")).to_be_hidden()
                    assert page.locator("#camera-preview").evaluate("v=>v.srcObject===null")
                    expect(page.locator("#voice-rate")).to_be_hidden()
                    page.locator(".studio-device-settings summary").click()
                    expect(page.locator("#voice-rate")).to_be_visible()
                    assert page.locator(".studio-jump").is_visible()
                    page.locator(".studio-jump").click()
                    expect(page.locator("#voice-controls")).to_be_in_viewport()
                    page.locator("#answer").fill("Um I built a project")
                    page.evaluate("window.dispatchEvent(new CustomEvent('ic:dictation-complete',{detail:{text:'Um I built a project',elapsedMs:5000}}))")
                    expect(page.locator("#speech-coaching")).to_be_visible()
                    expect(page.locator("#speech-pace")).to_have_text("60 wpm")
                    expect(page.locator("#speech-fillers")).to_have_text("1")
                    page.locator("#answer").fill("I built a project")
                    expect(page.locator("#speech-edited")).to_be_visible()
                    page.locator("#dismiss-speech-coaching").click()
                    expect(page.locator("#speech-coaching")).to_be_hidden()
                    expect(page.locator("#answer")).to_be_focused()
                    page.locator("#answer").fill("")
                    print("STUDIO CAMERA, MIC, PAUSE CLEANUP, SPEECH PANEL, LANDSCAPE, SETTINGS AND MOBILE JUMP PASS",flush=True)

                page.locator("#answer").fill(f"Example response {seq}")
                page.locator("#answer-form button[type=submit]").click()
                expect(page.locator("#question-progress-label")).to_have_text(f"{seq//2+1} of 3 answered")
                if seq<4:
                    expect(page.locator("#room-status")).to_contain_text("Question queued")
                    expect(page.locator("#answer")).to_be_disabled()
                    page.reload()
                    expect(page.locator("#transcript")).to_contain_text(f"Example response {seq}")
                    expect(page.locator("#room-status")).to_contain_text("Question queued")
            expect(page.locator(".call-stage")).to_have_attribute("data-call-state","completed")
            expect(page.locator("#call-start")).to_be_disabled()
            expect(page.locator(".call-stage")).to_have_attribute("data-audio-suspended","true")
            page.locator("#review-link").click()
            expect(page.locator("#report-status")).to_contain_text("Your answers are saved")
            sizes()
            print("ADAPTIVE SETUP, THREE QUESTIONS, RELOAD, SUBMISSION AND REVIEW PASS",flush=True)
            sid=create()
            assert process(sid,0)=="published"
            page.locator("#refresh-question").click()
            expect(page.locator("#answer")).to_be_enabled()
            page.locator("#answer").fill("Saved before failure")
            page.locator("#answer-form button[type=submit]").click()
            expect(page.locator("#room-status")).to_contain_text("Question queued")
            class Invalid:
                async def generate(self,request):return "not json"
            assert process(sid,2,Invalid())=="failed"
            page.locator("#refresh-question").click()
            expect(page.locator("#room-status")).to_contain_text("generation failed")
            expect(page.locator("#question-text")).to_have_text("Question unavailable")
            expect(page.locator("#transcript")).to_contain_text("Saved before failure")
            expect(page.locator("#answer")).to_be_disabled()
            page.reload()
            expect(page.locator("#room-status")).to_contain_text("generation failed")
            sizes()
            assert not errors,errors
            print(f"FAILURE STATE, SAVED ANSWER, {checks} WIDTH CHECKS AND NO JS ERRORS PASS",flush=True)
            browser.close()
    finally:case.tearDown()
if __name__=="__main__":main()
