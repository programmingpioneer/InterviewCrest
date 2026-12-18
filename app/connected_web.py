"""Local HTTPS integration only; separate from public design previews."""
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from app.local_app import create_local_app
from app.modules.auth.service import resolve_session

ROOT = Path(__file__).resolve().parent

def create_connected_app(database_path: Path, base_url: str, *, enable_adaptive_fixture=False, allow_loopback_preview_http=False):
    parsed = urlsplit(base_url)
    local_preview = allow_loopback_preview_http is True and base_url in {"http://localhost:8774","http://localhost:8775"}
    if not local_preview and (parsed.scheme != "https" or parsed.hostname not in {"localhost", "127.0.0.1", "testserver"}):
        raise ValueError("Local HTTPS origin required")
    app = create_local_app(database_path, base_url, enable_adaptive_fixture=enable_adaptive_fixture)
    if local_preview:
        from starlette.middleware.trustedhost import TrustedHostMiddleware
        app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost"])

    app.mount("/v2-static", StaticFiles(directory=ROOT/"static"), name="connected-static")
    from app.modules.learning.router import router as learning_router
    app.include_router(learning_router)
    from app.public_pages import router as public_router, public_page
    app.include_router(public_router)

    @app.get("/login", response_class=HTMLResponse)
    def login():
        source = (ROOT/"templates"/"login.html").read_text(encoding="utf-8")
        source = source.replace("Interface preview — account submission is not enabled yet.", "Local account sign-in. Use test accounts only.")
        source = source.replace("<form><fieldset disabled>", '<form id="connected-login" method="post"><fieldset>')
        source = source.replace("</form>", '</form><p id="login-status" role="status" aria-live="polite"></p>')
        return HTMLResponse(source.replace("</body>", '<script src="/v2-static/auth-login.js" defer></script></body>'), headers={"Cache-Control":"no-store"})

    @app.get("/dashboard")
    def dashboard(request: Request):
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse("/login", status_code=303)
            from sqlalchemy import select, func
            from app.db.models import InterviewSession, Evaluation, Category, AdaptiveInterview
            from html import escape
            completed = db.scalar(select(func.count()).select_from(InterviewSession).where(InterviewSession.user_id == user.id, InterviewSession.status == "completed"))
            rows = db.execute(select(InterviewSession, Category.name).join(Category, Category.id == InterviewSession.category_id).where(InterviewSession.user_id == user.id).order_by(InterviewSession.id.desc()).limit(10)).all()
            started = db.scalar(select(func.count()).select_from(InterviewSession).where(InterviewSession.user_id == user.id, InterviewSession.status != "created"))
            average = db.scalar(select(func.avg(Evaluation.score)).join(InterviewSession, InterviewSession.id == Evaluation.session_id).where(InterviewSession.user_id == user.id, InterviewSession.status == "completed", Evaluation.version == 1, ~select(AdaptiveInterview.session_id).where(AdaptiveInterview.session_id==InterviewSession.id, AdaptiveInterview.provider=="fixture").exists()))
            name = escape(user.name)
            items = []
            labels = {"created":"Ready to start","in_progress":"In progress","submitted":"Awaiting evaluation","evaluating":"Evaluating","completed":"Completed","evaluation_failed":"Evaluation unavailable"}
            for session, category in rows:
                label = labels.get(session.status,"Unavailable")
                config = db.get(AdaptiveInterview,session.id)
                if config is not None and config.provider=="fixture":
                    label += " (offline test)"
                active = session.status in ("created","in_progress")
                target = "room" if active else "results"
                action = "Start session" if session.status == "created" else "Resume session" if active else "View review"
                items.append(f'<article class="session-row"><div><h3>{escape(category)}</h3><p>{escape(session.level.title())} | {session.created_at:%d %b %Y}</p></div><span class="session-status">{label}</span><a class="button secondary" href="/interview/{target}/{session.id}">{action}</a></article>')
            history = "".join(items)
            resume = next((session.id for session, category in rows if session.status == "in_progress"), None)
        source = (ROOT/"templates"/"dashboard.html").read_text(encoding="utf-8")
        source = source.replace("Your interview dashboard", f"Welcome, {name}")
        source = source.replace("Local preview", "Local account")
        source = source.replace("Local interface preview", "Local practice workspace")
        source = source.replace('<strong class="metric">\u2014</strong><p>No account data loaded</p>', f'<strong class="metric">{completed}</strong><p>Completed sessions</p>', 1)
        source = source.replace('<strong class="metric">\u2014</strong><p>No account data loaded</p>', f'<strong class="metric">{started}</strong><p>Started practice sessions</p>')
        if average is not None:
            source = source.replace('<strong class="metric">\u2014</strong><p>Complete an evaluated interview</p>', f'<strong class="metric">{average:.0f}/100</strong><p>Evaluated sessions only</p>')
        if resume is not None:
            source = source.replace('<p class="note">Choose a role', f'<a class="button secondary resume-action" href="/interview/room/{resume}">Resume last practice</a><p class="note">Choose a role')
        source = source.replace('<div class="empty-panel"><h3>No interview history loaded</h3><p>Saved sessions will appear here when your account is connected.</p></div>', '<div class="session-list">'+history+'</div>' if history else '<div class="empty-panel"><h3>No interviews yet</h3><p>Your saved interviews will appear here.</p></div>')
        source = source.replace('</aside>', '<button id="logout" class="button secondary" type="button">Sign out</button><p id="logout-status" role="status"></p></aside>')
        return HTMLResponse(source.replace('</body>', '<script src="/v2-static/dashboard.js" defer></script></body>'), headers={"Cache-Control":"no-store"})

    @app.get("/register", response_class=HTMLResponse)
    def register():
        source = (ROOT/"templates"/"register.html").read_text(encoding="utf-8")
        source = source.replace("Interface preview — account submission is not enabled yet.", "Local test accounts only. Email delivery is simulated.")
        source = source.replace("<form><fieldset disabled>", '<form id="connected-register" method="post"><fieldset>')
        source = source.replace("</form>", '</form><p id="register-status" role="status" aria-live="polite"></p>')
        return HTMLResponse(source.replace("</body>", '<script src="/v2-static/auth-register.js" defer></script></body>'), headers={"Cache-Control":"no-store"})

    @app.get("/verify-email", response_class=HTMLResponse)
    def verify_email():
        source = (ROOT/"templates"/"verify-email.html").read_text(encoding="utf-8")
        source = source.replace("Interface preview — submission is not enabled yet.", "Local test verification. Real email delivery and resend are not enabled.")
        source = source.replace("<form><fieldset disabled>", '<form id="connected-verify" method="post"><fieldset>')
        source = source.replace('type="button">Resend code', 'type="button" disabled>Resend code')
        source = source.replace("</form>", '</form><p id="verify-status" role="status" aria-live="polite"></p>')
        return HTMLResponse(source.replace("</body>", '<script src="/v2-static/auth-verify.js" defer></script></body>'), headers={"Cache-Control":"no-store"})

    def recovery_page(mode):
        source = (ROOT/"templates"/("reset-password.html" if mode == "reset" else "forgot-password.html")).read_text(encoding="utf-8")
        source = source.replace("Interface preview \u2014 submission is not enabled yet.", "Local test recovery. Email delivery is simulated.")
        source = source.replace("<form><fieldset disabled>", f'<form id="recovery-form" method="post" data-mode="{mode}"><fieldset>')
        if mode == "reset":
            source = source.replace('<label for="password">', '<label for="email">Account email</label><input id="email" name="email" type="email" autocomplete="email" required><label for="password">')
            source = source.replace('id="password" type=', 'id="password" name="password" type=').replace('id="confirm" type=', 'id="confirm" name="confirm" type=')
        source = source.replace("</form>", '</form><p id="recovery-status" role="status" aria-live="polite"></p>')
        return HTMLResponse(source.replace("</body>", '<script src="/v2-static/auth-recovery.js" defer></script></body>'), headers={"Cache-Control":"no-store", "Referrer-Policy":"no-referrer"})

    @app.get("/forgot-password", response_class=HTMLResponse)
    def forgot_page():
        return recovery_page("forgot")

    @app.get("/reset-password", response_class=HTMLResponse)
    def reset_page():
        return recovery_page("reset")

    @app.get("/interview/setup")
    def setup_page(request: Request):
        with app.state.session_factory() as db:
            if resolve_session(db, request.cookies.get("ic_session", "")) is None:
                return RedirectResponse("/login", status_code=303)
        import re
        source = (ROOT/"templates"/"interview-setup.html").read_text(encoding="utf-8")
        source = source.replace('<form id="setup-form">','<form id="setup-form" method="post">')
        fixture_option = '<option value="adaptive">Adaptive workflow (local fixture test)</option>' if app.state.adaptive_fixture_enabled else '<option value="adaptive" disabled>Adaptive AI (not available yet)</option>'
        source = source.replace('<div class="setup-fields">','<div class="setup-fields"><div><label for="engine">Interview engine</label><select id="engine" name="engine"><option value="scripted">Scripted practice</option>'+fixture_option+'</select></div>',1)
        if app.state.adaptive_fixture_enabled:
            source = source.replace('Start with three scripted English questions. Role-specific AI questions and automated scoring are in development.','Choose scripted practice or the offline adaptive workflow test. Fixture questions require an explicitly run local worker; no live AI service is connected.')

        source = re.sub(r'(<select id="role"[^>]*>).*?</select>', r'\1<option value="">Loading roles...</option></select>', source)
        for label,value in (("Student / Intern","student"),("Entry level","entry"),("Mid-level","mid"),("Senior","senior")):
            source = source.replace(f'<option>{label}</option>',f'<option value="{value}">{label}</option>')
        source = source.replace('<option>Urdu</option>','<option disabled>Urdu (coming later)</option>').replace('<option>Voice</option>','<option disabled>Voice (coming later)</option>')
        source = source.replace('<option>Technical</option>','<option disabled>Technical (coming later)</option>').replace('<option>Behavioral</option>','<option disabled>Behavioral (coming later)</option>')
        source = source.replace('type="button" disabled>Start interview','type="submit" disabled>Start practice')
        source = source.replace('<p><a class="resource-link" href="/interview/room">Try scripted text demo</a></p>','<p id="setup-status" role="status" aria-live="polite"></p>')
        source = source.replace('Local preview: selections work, but session creation is not connected yet.','Your selected role and level are saved. Optional voice dictation and camera preview are available inside the studio on supported browsers.')
        return HTMLResponse(source.replace('</body>','<script src="/v2-static/connected-setup.js" defer></script></body>'),headers={"Cache-Control":"no-store"})

    @app.get("/interview/room/{session_id}")
    def room_page(session_id: int, request: Request):
        from sqlalchemy import select
        from app.db.models import InterviewSession, AdaptiveInterview
        from fastapi import HTTPException
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse("/login", status_code=303)
            session = db.scalar(select(InterviewSession).where(InterviewSession.id == session_id, InterviewSession.user_id == user.id))
            if session is None:
                raise HTTPException(404, "Interview not found")
            config = db.get(AdaptiveInterview, session_id)
            adaptive = config is not None
            if adaptive and (not app.state.adaptive_fixture_enabled or (config.provider,config.model)!=("fixture","offline")):
                raise HTTPException(503,"Adaptive practice is not available")

        source = (ROOT/"templates"/"connected-room.html").read_text(encoding="utf-8")
        source = source.replace("SESSION_ID",str(session_id)).replace("ENGINE_MODE","adaptive" if adaptive else "scripted")
        source = source.replace("MODE_LABEL","Offline adaptive workflow" if adaptive else "Saved scripted practice")
        source = source.replace("MODE_DESCRIPTION","Offline test questions; no live AI provider." if adaptive else "Scripted questions; no AI provider connected.")
        source = source.replace("QUESTION_MODE","Local fixture questions" if adaptive else "Scripted questions")
        source = source.replace("REFRESH_CONTROL",'<button id="refresh-question" class="button secondary" type="button" hidden>Check question status</button>' if adaptive else '')
        return HTMLResponse(source,headers={"Cache-Control":"no-store"})

    @app.get("/interview/results/{session_id}")
    def results_page(session_id: int, request: Request):
        from sqlalchemy import select
        from app.db.models import InterviewSession, AdaptiveInterview
        from fastapi import HTTPException
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse("/login", status_code=303)
            owned = db.scalar(select(InterviewSession.id).where(InterviewSession.id == session_id, InterviewSession.user_id == user.id))
            if owned is None:
                raise HTTPException(404, "Interview not found")
            config=db.get(AdaptiveInterview,session_id)
            if config is not None and (not app.state.adaptive_fixture_enabled or (config.provider,config.model)!=("fixture","offline")):
                raise HTTPException(503,"Adaptive evaluation not available")
        source = (ROOT/"templates"/"connected-results.html").read_text(encoding="utf-8").replace("SESSION_ID",str(session_id))
        return HTMLResponse(source,headers={"Cache-Control":"no-store"})

    @app.get("/", response_class=HTMLResponse)
    def public_landing():
        return public_page("/")

    @app.get("/learning", response_class=HTMLResponse)
    def learning():
        return HTMLResponse((ROOT/"templates"/"learning.html").read_text(encoding="utf-8"))

    @app.get("/settings", response_class=HTMLResponse)
    def settings_preview(request: Request):
        from html import escape
        with app.state.session_factory() as db:
            user = resolve_session(db, request.cookies.get("ic_session", ""))
            if user is None:
                return RedirectResponse("/login", status_code=303)
            name, email = escape(user.name, quote=True), escape(user.email, quote=True)
        source = (ROOT/"templates"/"settings.html").read_text(encoding="utf-8")
        source = source.replace('id="settings-name">Candidate account', f'id="settings-name">{name}')
        source = source.replace('id="settings-email">Account not connected', f'id="settings-email">{email}')
        source = source.replace('id="settings-verification" class="settings-state">Preview', 'id="settings-verification" class="settings-state">Email verified')
        source = source.replace('<span class="tag">Local preview</span>', '<span class="tag">Local account</span>')
        source = source.replace('id="name" autocomplete="name" placeholder="Account not loaded"', f'id="name" autocomplete="name" value="{name}"')
        source = source.replace('id="email" type="email" autocomplete="email" placeholder="Account not loaded"', f'id="email" type="email" autocomplete="email" value="{email}"')
        source = source.replace('</aside>', '<button id="logout" class="button secondary" type="button">Sign out</button><p id="logout-status" role="status"></p></aside>')
        source = source.replace('</body>', '<script src="/v2-static/dashboard.js" defer></script></body>')
        return HTMLResponse(source,headers={"Cache-Control":"no-store"})

    return app
