from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.main import create_app
root=Path(__file__).resolve().parent
app=create_app()
from app.modules.learning.router import router as learning_router
app.include_router(learning_router)
from app.public_pages import router as public_router, public_page
app.include_router(public_router)
app.mount("/v2-static",StaticFiles(directory=root/"static"),name="v2-static")
@app.get("/",include_in_schema=False)
def landing():
    return public_page("/")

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
    return FileResponse(root/"templates"/"dashboard.html")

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
