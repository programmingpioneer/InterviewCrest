"""Owner-only loopback preview. Disposable demo data, no cloud integrations."""
import asyncio
import json
import secrets
import sys
import tempfile
from pathlib import Path
from html import escape

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from fastapi import HTTPException,Request
from fastapi.responses import HTMLResponse,FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import select
from app.connected_web import create_connected_app
from app.main import require_local_release
from app.core.config import Settings
from app.db.models import Base,User,Category,InterviewSession,AIQuestionJob,utcnow
from app.db.session import build_engine
from app.modules.auth.security import hash_password
from app.modules.interviews.adaptive import create_adaptive,submit_adaptive_answer
from app.modules.interviews.ai_worker import QuestionWorker
from app.modules.evaluation.worker import EvaluationWorker
from app.integrations.ai_provider import AIGateway

PORT=8774
BASE=f"http://localhost:{PORT}"
ROOT=Path(__file__).resolve().parents[1]/"app"/"templates"
PAGES={"landing":"landing.html","login":"login.html","register":"register.html","verify-email":"verify-email.html","forgot-password":"forgot-password.html","reset-password":"reset-password.html","interview-setup":"interview-setup.html","interview-room":"interview-room.html","interview-results":"interview-results.html","learning":"learning.html","settings":"settings.html","admin":"admin-studio.html"}
EMAIL="preview@example.com"
QUESTIONS=["Describe a university or personal project you worked on.","Explain how you solved a challenging problem in that project.","How would you improve your solution next time?"]
ANSWERS=["I built a small study planner and organized the requirements.","I tested the input validation and fixed errors in the workflow.","I would add more tests and gather user feedback."]
class Fixture:
    async def generate(self,request):
        turns=request["context"]["turns"]
        if request["operation"]=="question":
            return json.dumps({"question":QUESTIONS[len(turns)//2]})
        return json.dumps({"rubric":"general-practice-v1","overall":72,"communication":68,"technical":None,"strengths":["Clear project example"],"improvements":["Structure examples and explain testing"],"next_steps":["Practice the STAR method"],"answers":[{"sequence":i,"evidence":turns[i]["content"],"feedback":"Illustrative feedback: explain your contribution in more detail."} for i in (1,3,5)]})

async def seed(app,password):
    factory=app.state.session_factory
    with factory() as db:
        user=User(email=EMAIL,name="Preview Candidate",password_hash=hash_password(password),verified_at=utcnow())
        db.add(user)
        categories=[Category(name=name,slug=slug) for name,slug in [("Software Engineering","software-engineering"),("Frontend Developer","frontend"),("Backend Developer","backend"),("Data Analyst","data-analyst"),("General HR","general-hr")]]
        db.add_all(categories);db.flush()
        uid,cid=user.id,categories[0].id
        session=InterviewSession(user_id=uid,category_id=cid,level="student",language="en",status="created")
        db.add(session);db.flush();room=session.id
        fixture=create_adaptive(db,uid,{"category_id":cid,"level":"student","language":"en","provider":"fixture","model":"offline"})
        sid=fixture.id;db.commit()
    gateway=AIGateway(Fixture())
    worker=QuestionWorker(factory,gateway,provider="fixture",model="offline")
    for seq in (0,2,4):
        with factory() as db:
            jid=db.scalar(select(AIQuestionJob.id).where(AIQuestionJob.session_id==sid,AIQuestionJob.sequence==seq))
        if await worker.run(jid)!="published":raise RuntimeError("Preview fixture question failed")
        with factory() as db:
            submit_adaptive_answer(db,sid,uid,{"sequence":seq,"answer":ANSWERS[seq//2]});db.commit()
    if await EvaluationWorker(factory,gateway,provider="fixture",model="offline").run(sid)!="completed":
        raise RuntimeError("Preview fixture evaluation failed")
    return room,sid

def main():
    require_local_release()
    import argparse
    global PORT, BASE
    parser=argparse.ArgumentParser(description="Disposable local InterviewCrest preview")
    parser.add_argument("--port",type=int,choices=(8774,8775,8776),default=8774)
    PORT=parser.parse_args().port
    BASE=f"http://localhost:{PORT}"
    password=secrets.token_urlsafe(18)
    with tempfile.TemporaryDirectory(prefix="interviewcrest-preview-") as directory:
        path=Path(directory)/"preview.sqlite"
        engine=build_engine(Settings("development",BASE,"","sqlite:///"+path.as_posix()))
        Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(path,BASE,enable_adaptive_fixture=True,allow_loopback_preview_http=True)
        app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost"])
        room,sid=asyncio.run(seed(app,password))
        @app.get("/preview",response_class=HTMLResponse)
        def gallery():
            connected=[("Home","/"),("Features","/features"),("How it works","/how-it-works"),("Live Interview","/live-interview"),("About","/about"),("Sign in","/login"),("Practice history","/guest/history"),("Configure interview","/interview/setup"),("Latest connected studio",f"/interview/room/{room}"),("Sample offline evaluation",f"/interview/results/{sid}"),("Learning Hub","/learning-hub"),("My Progress","/my-progress"),("Saved Questions","/saved-questions"),("Preparation library","/learning"),("Account settings","/settings")]
            links=lambda items:"".join(f'<a class="button secondary" href="{escape(url,quote=True)}">{escape(name)}</a>' for name,url in items)
            visuals=[(key.replace("-"," ").title(),f"/preview/design/{key}") for key in PAGES]
            return HTMLResponse('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>InterviewCrest preview gallery</title><link rel="stylesheet" href="/v2-static/site.css"><link rel="stylesheet" href="/v2-static/candidate-v2.css"></head><body class="candidate-v2 workspace"><main class="wrap section"><p class="eyebrow">LOCAL DEVELOPMENT / DEMO ONLY</p><h1>InterviewCrest preview gallery</h1><p class="lead">Review the current candidate application and individual design previews. Sign in with the temporary demo account shown in the launcher terminal for connected pages. Use synthetic data only.</p><section class="auth-card"><h2>Connected application</h2><p>Scripted practice works locally. The seeded report is explicitly synthetic. New adaptive jobs need a manual worker; real AI and email are not connected.</p><div class="actions">'+links(connected)+'</div></section><section class="auth-card" style="margin-top:20px"><h2>Individual design previews</h2><p>Visual inspection only. Admin is not connected to management actions.</p><div class="actions">'+links(visuals)+'</div></section></main></body></html>',headers={"Cache-Control":"no-store"})
        @app.get("/preview/design/{page}",include_in_schema=False)
        def design(page:str):
            if page not in PAGES:raise HTTPException(404,"Unknown preview")
            if page=="landing":
                from app.public_pages import public_page
                return public_page("/")
            return FileResponse(ROOT/PAGES[page],headers={"Cache-Control":"no-store"})
        @app.get("/preview/admin",include_in_schema=False)
        def admin():
            return FileResponse(ROOT/"admin-studio.html",headers={"Cache-Control":"no-store"})
        print("PREVIEW URL: "+BASE+"/preview",flush=True)
        print("DEMO EMAIL: "+EMAIL,flush=True)
        print("DEMO PASSWORD: "+password,flush=True)
        print(f"STUDIO: {BASE}/interview/room/{room}",flush=True)
        print(f"SAMPLE REPORT: {BASE}/interview/results/{sid}",flush=True)
        print("Local disposable data only. Stop with Ctrl+C. Do not enter real credentials.",flush=True)
        try:uvicorn.run(app,host="127.0.0.1",port=PORT,proxy_headers=False,access_log=False)
        finally:app.state.engine.dispose()

if __name__=="__main__":main()
