"""Independent V2 API entry point; legacy main.py remains unchanged."""
import os
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.api.v1.router import router

def require_local_release():
    """No current entry point is a production or staging adapter."""
    if (os.environ.get("IC_ENV","development") not in {"development","test"}
            or os.environ.get("RENDER", "").strip().lower()=="true"):
        raise ValueError("InterviewCrest release HOLD: production runtime is not configured")


def create_app(*,enable_docs=True):
    require_local_release()
    app = FastAPI(title="InterviewCrest V2", version="0.1.0",
                  docs_url="/docs" if enable_docs else None,
                  redoc_url="/redoc" if enable_docs else None,
                  openapi_url="/openapi.json" if enable_docs else None)
    # Pydantic includes raw submitted inputs (including answer transcripts and
    # invalid object keys) in its default validation diagnostics. Never return
    # those inputs from this API; specific private routes may add safer wording.
    @app.exception_handler(RequestValidationError)
    async def private_validation_error(request, exc):
        return JSONResponse({"detail": "Invalid request data"}, status_code=422,
                            headers={"Cache-Control": "no-store"})
    app.include_router(router)
    return app

app = create_app()
