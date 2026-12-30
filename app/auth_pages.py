"""Shared real auth page rendering; providers are explicitly injected."""
from pathlib import Path
from html import escape
from urllib.parse import urlencode
import re
from fastapi import Request
from fastapi.responses import HTMLResponse
from app.modules.interviews.workspace import workspace_path

ROOT=Path(__file__).resolve().parent

def google_option(source, app, report_id=None):
    if getattr(app.state,"google_provider",None) is None:
        return source.replace("Not configured","Temporarily unavailable")
    url="/api/v1/auth/google/start"
    if report_id and re.fullmatch(r"[0-9a-f]{32}",report_id):
        url+="?"+urlencode({"guest_report":report_id})
    match=re.search(r'<button class="ic-google-option"[^>]*>(.*?)</button>',source,re.S)
    if not match:return source
    content=re.sub(r'<span id="google-unavailable-note"[^>]*>.*?</span>',"",match.group(1),flags=re.S)
    link='<a class="ic-google-option" href="'+escape(url,quote=True)+'">'+content+'</a>'
    notice='<p class="ic-google-consent">By continuing, you agree to our <a href="/terms">Terms</a> and <a href="/privacy">Privacy Policy</a>.</p>'
    return source[:match.start()]+link+notice+source[match.end():]

def register_auth_pages(app):
    @app.get("/login", response_class=HTMLResponse)
    def login(request: Request):
        from app.modules.learning.lessons import LESSONS
        topic = request.query_params.get("topic")
        destination = workspace_path("topic",topic=topic) if topic in LESSONS else "/"
        guide = request.query_params.get("guide")
        if guide in LESSONS:
            destination = f"/v2-static/public-guides/{guide}.html#bookmark"
        elif request.query_params.get("view") == "role":
            destination = "/role-interview"
        elif request.query_params.get("view") == "topic":
            destination = "/topic-interview"
        elif request.query_params.get("view") == "article":
            from app.modules.interviews.guest_content import ARTICLES
            slug=request.query_params.get("slug","")
            if slug in ARTICLES:destination="/articles/"+slug
        elif request.query_params.get("view") == "profile":
            destination = "/profile"
        elif request.query_params.get("view") == "my-profile":
            destination = "/profile/me"
        elif request.query_params.get("view") in {"history","progress"}:
            kind=request.query_params.get("kind")
            section=request.query_params["view"]
            destination = workspace_path(kind,section) if kind in {"topic","role"} else "/interview/history" if section=="history" else "/my-progress"
        elif request.query_params.get("view") in {"report","room"}:
            identifier=request.query_params.get("id","")
            if len(identifier)<=10 and identifier.isascii() and identifier.isdigit() and 0<int(identifier)<=2147483647:
                dest_type="results" if request.query_params.get("view")=="report" else "room"
                kind=request.query_params.get("kind")
                destination=workspace_path(kind,("reports" if dest_type=="results" else "room")+f"/{int(identifier)}") if kind in {"topic","role"} else f"/interview/{dest_type}/{int(identifier)}"
        elif request.query_params.get("view") == "saved-topics":
            destination = "/saved-topics"
        elif request.query_params.get("view") == "guest-history":
            destination = "/guest/history"
        elif request.query_params.get("view") == "guest-report":
            import re
            identifier = request.query_params.get("id", "")
            if re.fullmatch(r"[0-9a-f]{32}", identifier):
                destination = f"/guest/score/{identifier}?open=1"
        import re
        from html import escape
        from fastapi import HTTPException
        from app.modules.interviews import guest
        from app.modules.interviews.guest_content import LEVELS
        from app.modules.interviews.history import fill
        source = (ROOT/"templates"/"login-exact.html").read_text(encoding="utf-8")
        item = None
        state = None
        with app.state.session_factory() as db:
            user = guest.user_for(db, request)
            identifier = request.query_params.get("id", "")
            if request.query_params.get("view") == "guest-report" and re.fullmatch(r"[0-9a-f]{32}", identifier):
                try:
                    candidate=guest.owned(db,request,identifier)
                    candidate_state=guest.state_of(candidate)
                    if candidate_state.get("finished"):
                        item,state=candidate,candidate_state
                except HTTPException:
                    pass
            report=state is not None
            value=guest.score_for(state)["value"] if report else None
            pending=guest.pending(item) if report else False
            role=escape(state["role"]) if report else ""
            level=escape(LEVELS[state["level"]]) if report else ""
        score_label=f"{value} / 100" if value is not None else "Not scored" if report else "Your account"
        note=f'<strong class="text-surface-white font-semibold">{role} &middot; {level}</strong> &mdash; Your completed interview report opens after sign-in.' if report else ("After signing in, start from the homepage and open your saved interviews from your profile menu." if destination=="/" else "Sign in to return to your requested page.")
        values={
            "DESTINATION":escape(destination,quote=True),
            "HAS_REPORT":"true" if report else "false",
            "ACCOUNT_STATE":"authenticated" if user else "guest",
            "HEADER_ACCOUNT_URL":"/profile" if user else "/register",
            "HEADER_ACCOUNT_LABEL":"My Account" if user else "Create Account",
            "BACK_URL":f"/guest/score/{item.id}" if report else "/",
            "BACK_LABEL":"Back to Quick Score" if report else "Back to home",
            "SESSION_BADGE":"Welcome Back &middot; Review syncing" if pending else "Welcome Back &middot; Session Ready" if report else "Welcome Back",
            "SESSION_SCORE":score_label,
            "BENEFIT_TITLE":"Continue to your interview report" if report else "Continue your interview practice",
            "BENEFIT_COPY":"Sign in to link your completed practice session, unlock detailed rubric coaching, and access your saved history." if report else "Sign in to review saved interviews, reference feedback and comparable progress.",
            "RETURN_NOTE":note,
            "FORM_INTRO":"Enter your credentials to continue to your completed interview report." if report else "Enter your credentials to access your account.",
            "SUBMIT_LABEL":"Sign In &amp; Return to Report" if report else "Sign In",
        }
        return HTMLResponse(fill(google_option(source,app,item.id if report else None),values),headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})

    @app.get("/register", response_class=HTMLResponse)
    def register(request: Request):
        import re
        from html import escape
        from fastapi import HTTPException
        from app.modules.interviews import guest
        from app.modules.interviews.history import fill
        source = (ROOT/"templates"/"register-exact.html").read_text(encoding="utf-8")
        if getattr(app.state, "durable_auth_mail", False):
            source = source.replace('id="connected-register"', 'id="connected-register" data-durable-verification="true"', 1)
        item = None
        state = None
        with app.state.session_factory() as db:
            user = guest.user_for(db, request)
            identifier = request.query_params.get("id", "")
            if request.query_params.get("view") == "guest-report" and re.fullmatch(r"[0-9a-f]{32}", identifier):
                try:
                    candidate = guest.owned(db, request, identifier)
                    candidate_state = guest.state_of(candidate)
                    if candidate_state.get("finished"):
                        item, state = candidate, candidate_state
                except HTTPException:
                    pass
            report = state is not None
            value = guest.score_for(state)["value"] if report else None
            pending = guest.pending(item) if report else False
            role = escape(state["role"]) if report else ""
        score_label = f"{value} / 100" if value is not None else "Not scored" if report else "Free"
        return_note = ("After verification and sign in, you can open your completed <strong class=\"text-surface-white font-semibold\">" + role + (" (" + str(value) + "/100)" if value is not None else "") + "</strong> report.") if report else "Verify your email, sign in, and start tracking your interview practice."
        values = {
            "HAS_REPORT": "true" if report else "false",
            "ACCOUNT_STATE": "authenticated" if user else "guest",
            "HEADER_ACCOUNT_URL": "/profile" if user else "/login",
            "HEADER_ACCOUNT_LABEL": "My Account" if user else "Sign In",
            "BACK_URL": f"/guest/score/{item.id}" if report else "/",
            "BACK_LABEL": "Back to Quick Score" if report else "Back to home",
            "SESSION_BADGE": "Review syncing" if pending else "Session Ready" if report else "Free Account",
            "SESSION_SCORE": score_label,
            "BENEFIT_TITLE": "Save your progress &amp; unlock your full report" if report else "Build interview confidence with practice",
            "BENEFIT_COPY": "Create a free InterviewCrest account to keep this session and unlock deeper rubric coaching." if report else "Create an account to save your practice, revisit available feedback and track your improvement.",
            "RETURN_NOTE": return_note,
            "FORM_INTRO": "Your completed guest session will remain linked after verification and sign in." if report else "Create a free account and verify your email to get started.",
            "VERIFICATION_NOTICE": '<p class="font-body text-body-sm text-ink-muted">Email verification is currently available for test accounts only.</p>' if getattr(app.state, "disposable_guest_preview", False) else '<p class="font-body text-body-sm text-ink-muted">Email verification is required before signing in.</p>',
        }
        return HTMLResponse(fill(google_option(source,app,item.id if report else None), values), headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})

    @app.get("/verify-email", response_class=HTMLResponse)
    def verify_email():
        source = (ROOT/"templates"/"verify-email.html").read_text(encoding="utf-8")
        source = source.replace("Interface preview — submission is not enabled yet.", "Request a verification code to continue.")
        source = source.replace("<form><fieldset disabled>", '<form id="connected-verify" method="post"><fieldset>')
        source = source.replace('type="button">Resend code', 'type="button" disabled>Resend code')
        source = source.replace("</form>", '</form><p id="verify-status" role="status" aria-live="polite"></p>')
        if getattr(app.state, "durable_auth_mail", False):
            source = source.replace('id="connected-verify"', 'id="connected-verify" data-durable-verification="true"', 1)
        return HTMLResponse(source.replace("</body>", '<script src="/v2-static/auth-verify.js?v=20261231-initial-delivery" defer></script></body>'), headers={"Cache-Control":"no-store"})

    def recovery_page(mode):
        source = (ROOT/"templates"/("reset-password.html" if mode == "reset" else "forgot-password.html")).read_text(encoding="utf-8")
        source = source.replace("Interface preview \u2014 submission is not enabled yet.", "Request password recovery.")
        source = source.replace("<form><fieldset disabled>", f'<form id="recovery-form" method="post" data-mode="{mode}"><fieldset>')
        if not getattr(app.state,"durable_auth_mail",False):
            source=source.replace('id="recovery-form"', 'id="recovery-form" data-email-available="false"')
            source=source.replace("If an account exists, check your inbox for reset instructions.","Email recovery is temporarily unavailable.")
        if mode == "reset":
            source = source.replace('<label for="password">', '<label for="email">Account email</label><input id="email" name="email" type="email" autocomplete="email" required><label for="password">')
            source = source.replace('id="password" type=', 'id="password" name="password" type=').replace('id="confirm" type=', 'id="confirm" name="confirm" type=')
        source = source.replace("</form>", '</form><p id="recovery-status" role="status" aria-live="polite"></p>')
        return HTMLResponse(source.replace("</body>", '<script src="/v2-static/auth-recovery.js?v=staging-ui-20261227" defer></script></body>'), headers={"Cache-Control":"no-store", "Referrer-Policy":"no-referrer"})

    @app.get("/forgot-password", response_class=HTMLResponse)
    def forgot_page():
        return recovery_page("forgot")

    @app.get("/reset-password", response_class=HTMLResponse)
    def reset_page():
        return recovery_page("reset")
