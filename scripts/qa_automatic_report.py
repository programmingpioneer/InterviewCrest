"""Run against a disposable connected preview containing an existing zero-point report."""
import argparse
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect
from app.modules.learning.practice import PRACTICE

parser=argparse.ArgumentParser()
parser.add_argument("--base",default="http://localhost:8776")
parser.add_argument("--report-id",type=int,required=True)
args=parser.parse_args()
base=args.base
password=os.environ["IC_QA_PREVIEW_PASSWORD"]
with sync_playwright() as p:
    b=p.chromium.launch(channel="msedge",headless=True)
    page=b.new_page(viewport={"width":1440,"height":900})
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(base+"/login");page.fill("#email","preview@example.com")
    page.fill("#password",password);page.locator("form button[type=submit]").click()
    page.wait_for_url("**/dashboard")
    page.goto(base+f"/interview/results/{args.report_id}")
    expect(page.locator("[data-report-score]")).to_have_text("0/100")
    expect(page.locator(".ic-auto-assessment")).to_have_count(3)
    expect(page.locator("[data-transcript-words]")).not_to_have_text("-")
    for width in (1440,1024,768,390,320):
        page.set_viewport_size({"width":width,"height":900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),width
    headers={"Origin":base,"Idempotency-Key":str(uuid4())}
    r=page.request.post(base+"/api/v1/interviews",headers=headers,data={
        "category_id":1,"level":"entry","language":"en","topic":"software-engineering/encapsulation"})
    assert r.ok,r.status
    sid=r.json()["id"]
    assert page.request.post(base+f"/api/v1/interviews/{sid}/start",headers={"Origin":base}).ok
    for i,(_,a) in enumerate(PRACTICE["software-engineering/encapsulation"]):
        assert page.request.post(base+f"/api/v1/interviews/{sid}/answers",headers={"Origin":base},data={"sequence":i*2,"answer":a}).ok
    page.goto(base+f"/interview/results/{sid}")
    expect(page.locator("[data-report-score]")).to_have_text("100/100")
    expect(page.locator(".ic-auto-check.matched")).to_have_count(9)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    page.reload();expect(page.locator("[data-report-score]")).to_have_text("100/100")
    page.locator(".ic-report-answer p").first.evaluate("(el)=>el.textContent='I have no idea'")
    assert page.request.get(base+f"/api/v1/interviews/{sid}/evaluation").json()["report"]["score"]==100
    page.goto(base+"/my-progress?kind=topic")
    expect(page.get_by_text("Recent Topic Interview Results")).to_be_visible(timeout=12000)
    expect(page.get_by_text("Reference coverage: 100/100",exact=True).first).to_be_visible()
    assert not errors,errors
    print("PASS server-saved 0 vs 100, responsive report, refresh, tampering resistance and progress.")
    b.close()
