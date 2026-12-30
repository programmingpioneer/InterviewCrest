"""Local HTTPS integration only; separate from public design previews."""
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from app.modules.auth.service import resolve_session
from app.modules.interviews.workspace import request_workspace, session_workspace, workspace_path

ROOT = Path(__file__).resolve().parent

from app.candidate_static import CandidateStaticFiles


def create_connected_app(database_path: Path, base_url: str, *, enable_adaptive_fixture=False, allow_loopback_preview_http=False):
    parsed = urlsplit(base_url)
    local_preview = allow_loopback_preview_http is True and base_url in {"http://localhost:8774","http://localhost:8775","http://localhost:8776","http://localhost:8777"}
    if not local_preview and (parsed.scheme != "https" or parsed.hostname not in {"localhost", "127.0.0.1", "testserver"}):
        raise ValueError("Local HTTPS origin required")
    from app.local_app import create_local_app
    app = create_local_app(database_path, base_url, enable_adaptive_fixture=enable_adaptive_fixture)
    return register_connected_pages(app,enable_adaptive_fixture=enable_adaptive_fixture)

def register_connected_pages(app,*,enable_adaptive_fixture=False,guest_registration=None):
    """Mount the same candidate pages on an explicitly composed application."""
    @app.get("/favicon.ico", include_in_schema=False)
    def browser_icon():
        icon=ROOT/"static"/"favicon.ico"
        return FileResponse(icon,media_type="image/x-icon") if icon.is_file() else FileResponse(ROOT/"static"/"favicon.svg",media_type="image/svg+xml")

    from app.modules.interviews.guest_routes import articles_router, landing_page, register_guest, roles
    app.include_router(articles_router)
    (guest_registration or register_guest)(app)
    assets=StaticFiles if enable_adaptive_fixture is True else CandidateStaticFiles
    app.mount("/v2-static", assets(directory=ROOT/"static"), name="connected-static")
    from app.modules.learning.router import router as learning_router
    app.include_router(learning_router)
    from app.public_pages import router as public_router
    app.include_router(public_router)

    from app.page_errors import register_page_errors
    register_page_errors(app)

    @app.get("/profile", response_class=HTMLResponse)
    def candidate_profile(request: Request):
        from app.account_pages import account_page
        return account_page(request,"profile")

    @app.get("/saved-topics")
    def saved_topics(request: Request):
        from sqlalchemy import select
        from app.db.models import SavedGuide
        from app.modules.learning.router import saved_page
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse("/login?view=saved-topics", status_code=303)
            keys = db.scalars(select(SavedGuide.topic).where(
                SavedGuide.user_id == user.id
            ).order_by(SavedGuide.saved_at.desc())).all()
            return saved_page(keys)

    @app.get("/topic-interview/progress")
    @app.get("/role-interview/progress")
    @app.get("/my-progress")
    @app.get("/saved-questions")
    def learning_workspace(request: Request):
        if request.url.path=="/my-progress":
            from app.modules.interviews.guest_routes import guest_progress_page
            return guest_progress_page(request)
        kind=request_workspace(request.url.path)
        with app.state.session_factory() as db:
            if resolve_session(db, request.cookies.get("ic_session", "")) is None:
                return RedirectResponse(f"/login?view=progress&kind={kind}" if kind else "/login", status_code=303)
        from app.modules.learning.router import page
        saved = request.url.path == "/saved-questions"
        return page("learning-workspace.html", {
            "TITLE": "Saved Questions" if saved else "My Progress",
            "VIEW": "saved" if saved else "progress",
            "SAVED_SEARCH": ('<div class="saved-search auth-card"><label class="sr-only" for="saved-search">Search loaded saved questions</label>'
                             '<input id="saved-search" type="search" placeholder="Search saved questions…" maxlength="100" disabled></div>') if saved else "",
            "INTRO": ("Keep questions here to revisit their answers and sources." if saved else
                      "Track the questions you marked as studied. Updated answers need a fresh review."),
        })

    from app.auth_pages import register_auth_pages
    register_auth_pages(app)

    @app.get("/topic-interview/history")
    @app.get("/role-interview/history")
    @app.get("/interview/history")
    def interview_history(request: Request):
        from app.modules.interviews.history import history_page
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                kind=request_workspace(request.url.path) or request.query_params.get("kind")
                return RedirectResponse("/login?view=history"+("&kind="+kind if kind in {"topic","role"} else ""), status_code=303)
            canonical=request_workspace(request.url.path)
            requested=canonical or request.query_params.get("kind")
            return history_page(db, user, "topic" if requested=="topic" else "role", canonical=bool(canonical))

    # Historical URLs remain safe redirects; there is no dashboard renderer.
    @app.get("/role-interview/dashboard", include_in_schema=False)
    @app.get("/dashboard", include_in_schema=False)
    def retired_dashboard(request: Request):
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
        return RedirectResponse("/guest/history" if user is not None else "/login", status_code=303)

    @app.get("/topic-interview")
    @app.get("/role-interview")
    @app.get("/interview/setup")
    def setup_page(request: Request):
        from urllib.parse import urlencode
        from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
        if (request.url.path == "/topic-interview" or request.query_params.get("view") == "topic"
                or request.query_params.get("topic")):
            return RedirectResponse("/articles", status_code=308)
        role=request.query_params.get("role","")
        valid=role in GUEST_ROLE_NAMES or (role.isascii() and role.isdigit() and len(role)<11)
        target="/guest/setup"+("?"+urlencode({"role":role}) if valid else "")
        return RedirectResponse(target,status_code=303)

    @app.get("/topic-interview/room/{session_id}")
    @app.get("/role-interview/room/{session_id}")
    @app.get("/interview/room/{session_id}")
    def room_page(session_id: int, request: Request):
        from sqlalchemy import select
        from app.db.models import InterviewSession, AdaptiveInterview, Category
        from app.modules.interviews.router import plan
        from app.modules.learning.lessons import LESSONS
        from html import escape
        from fastapi import HTTPException
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse(f"/login?view=room&id={session_id}"+("&kind="+request_workspace(request.url.path) if request_workspace(request.url.path) else ""), status_code=303)
            session = db.scalar(select(InterviewSession).where(InterviewSession.id == session_id, InterviewSession.user_id == user.id))
            if session is None:
                raise HTTPException(404, "Interview not found")
            kind=request_workspace(request.url.path)
            if kind and session_workspace(session)!=kind:raise HTTPException(404,"Interview not found")
            config = db.get(AdaptiveInterview, session_id)
            adaptive = config is not None
            if adaptive and (not app.state.adaptive_fixture_enabled or (config.provider,config.model)!=("fixture","offline")):
                raise HTTPException(503,"Adaptive practice is not available")
            saved = plan(session)
            topic = saved.get("topic")
            role_id = str(session.category_id) if saved.get("practice") == "role" else ""
            label = "Offline adaptive workflow" if adaptive else "Saved scripted practice"
            heading = "Interview studio"
            if topic:
                label = "Topic interview"
                heading = LESSONS[topic]["title"]
            elif role_id:
                label = "Role interview"
                heading = saved.get("role") or db.get(Category, session.category_id).name

        source = (ROOT/"templates"/"connected-room.html").read_text(encoding="utf-8")
        source = source.replace("FALLBACK_OPEN", '<details class="studio-device-settings"><summary>Type instead</summary>' if topic else "")
        source = source.replace("FALLBACK_CLOSE", "</details>" if topic else "")
        source = source.replace("SESSION_ID",str(session_id)).replace("ENGINE_MODE","adaptive" if adaptive else "scripted")
        source = source.replace("MODE_LABEL",label).replace("PRACTICE_HEADING",escape(heading))
        source = source.replace("TOPIC_ID",escape(topic or "")).replace("PRACTICE_ROLE_ID",role_id)
        source = source.replace("MODE_DESCRIPTION","Offline test questions; no live AI provider." if adaptive else "Scripted questions; no AI provider connected.")
        source = source.replace("QUESTION_MODE","Local fixture questions" if adaptive else "Scripted questions")
        source = source.replace("REFRESH_CONTROL",'<button id="refresh-question" class="button secondary" type="button" hidden>Check question status</button>' if adaptive else '')
        return HTMLResponse(source,headers={"Cache-Control":"no-store"})

    @app.get("/topic-interview/reports/{session_id}")
    @app.get("/role-interview/reports/{session_id}")
    @app.get("/interview/results/{session_id}")
    def results_page(session_id: int, request: Request):
        from sqlalchemy import select
        from app.db.models import InterviewSession, AdaptiveInterview
        from fastapi import HTTPException
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse(f"/login?view=report&id={session_id}"+("&kind="+request_workspace(request.url.path) if request_workspace(request.url.path) else ""), status_code=303)
            owned = db.scalar(select(InterviewSession.id).where(InterviewSession.id == session_id, InterviewSession.user_id == user.id))
            if owned is None:
                raise HTTPException(404, "Interview not found")
            session=db.get(InterviewSession,owned)
            kind=request_workspace(request.url.path)
            if kind and session_workspace(session)!=kind:raise HTTPException(404,"Interview not found")
            from app.modules.interviews.router import plan
            guest_report = plan(session).get("guest_report")
            if guest_report:
                return RedirectResponse(f"/guest/report/{guest_report}", status_code=303)
            if session.practice_plan and session.status=="submitted":
                from app.db.models import Category
                from app.modules.interviews.review import demo_review
                return demo_review(db,session,db.get(Category,session.category_id).name)
            config=db.get(AdaptiveInterview,session_id)
            if config is not None and (not app.state.adaptive_fixture_enabled or (config.provider,config.model)!=("fixture","offline")):
                raise HTTPException(503,"Adaptive evaluation not available")
        source = (ROOT/"templates"/"connected-results.html").read_text(encoding="utf-8").replace("SESSION_ID",str(session_id))
        return HTMLResponse(source,headers={"Cache-Control":"no-store"})

    @app.get("/", response_class=HTMLResponse)
    def public_landing(request: Request):
        from app.navbar_initial import initial_guest_nav
        with app.state.session_factory() as db:
            return initial_guest_nav(landing_page(roles(db)),request)

    @app.get("/learning", response_class=HTMLResponse)
    def learning():
        return HTMLResponse((ROOT/"templates"/"learning.html").read_text(encoding="utf-8"))

    @app.get("/settings", response_class=HTMLResponse)
    def settings_preview(request: Request):
        from app.account_pages import account_page
        return account_page(request,"settings")

    return app
