"""Independent V2 API entry point; legacy main.py remains unchanged."""
from fastapi import FastAPI
from app.api.v1.router import router

def create_app():
    app = FastAPI(title="InterviewCrest V2", version="0.1.0")
    app.include_router(router)
    return app

app = create_app()
