from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from app.main import create_app
root=Path(__file__).resolve().parent
app=create_app()
from app.page_errors import register_page_errors
register_page_errors(app)
from app.modules.interviews.guest_routes import articles_router, landing_page, page
app.include_router(articles_router)
from app.modules.learning.router import router as learning_router
app.include_router(learning_router)
from app.public_pages import router as public_router, public_page
app.include_router(public_router)
app.mount("/v2-static",StaticFiles(directory=root/"static"),name="v2-static")
@app.get("/",include_in_schema=False)
def landing(request: Request):
    from app.navbar_initial import initial_guest_nav
    return initial_guest_nav(landing_page(),request)

@app.get("/guest/setup", include_in_schema=False)
def guest_setup_preview():
    return page("/guest/setup", "Guest practice preview", '<section class="g-wrap g-section g-reader">'
                '<h1>Guest practice preview</h1><p>Open the connected local preview to start a practice session.</p>'
                '<a class="g-text" href="/how-it-works">See how practice works</a></section>')

@app.get("/account/delete", include_in_schema=False)
@app.get("/profile/me", include_in_schema=False)
@app.get("/profile/public-preview", include_in_schema=False)
@app.get("/profile", include_in_schema=False)
@app.get("/guest/history", include_in_schema=False)
@app.get("/interview/history", include_in_schema=False)
def history_preview():
    return RedirectResponse("/login", status_code=303)

@app.get("/login",include_in_schema=False)
def login_page():
    return FileResponse(root/"templates"/"login.html")

@app.get("/register",include_in_schema=False)
def register_page():
    return FileResponse(root/"templates"/"register.html")

@app.get("/verify-email",include_in_schema=False)
def verify_email_page():
    return FileResponse(root/"templates"/"verify-email.html")

@app.get("/forgot-password",include_in_schema=False)
def forgot_password_page():
    return FileResponse(root/"templates"/"forgot-password.html")

@app.get("/reset-password",include_in_schema=False)
def reset_password_page():
    return FileResponse(root/"templates"/"reset-password.html")

@app.get("/dashboard",include_in_schema=False)
def dashboard_preview():
    return RedirectResponse("/guest/history", status_code=303)

@app.get("/topic-interview",include_in_schema=False)
@app.get("/role-interview",include_in_schema=False)
@app.get("/interview/setup",include_in_schema=False)
def interview_setup_preview():
    return FileResponse(root/"templates"/"interview-setup.html")

@app.get("/interview/room",include_in_schema=False)
def interview_room_preview():
    return FileResponse(root/"templates"/"interview-room.html")

@app.get("/interview/results",include_in_schema=False)
def interview_results_preview():
    return FileResponse(root/"templates"/"interview-results.html")

@app.get("/learning",include_in_schema=False)
def learning_preview():
    return FileResponse(root/"templates"/"learning.html")

@app.get("/settings",include_in_schema=False)
def settings_preview():
    return FileResponse(root/"templates"/"settings.html")

@app.get("/preview/admin",include_in_schema=False)
def admin_studio_preview():
    return FileResponse(root/"templates"/"admin-studio.html")
