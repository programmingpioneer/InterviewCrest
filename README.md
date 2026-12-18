# InterviewCrest

Interview preparation platform: Learn, Practice, Perform. Current development checkpoint is a local FastAPI/SQLAlchemy application with reviewed-content infrastructure, scripted interview practice and offline adaptive/evaluation fixtures. Release HOLD.

## Local development

Use Python 3.14 and an isolated virtual environment. Install requirements and run the current test suite:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Launch the disposable, loopback-only preview (no real credentials or cloud services):

```powershell
.\.venv\Scripts\python.exe scripts\launch_preview.py --port 8775
```

Open http://localhost:8775/preview or http://localhost:8775/learning-hub. Port 8774 is also supported. Stop your own preview with Ctrl+C; restarting creates fresh temporary demo data. The launcher prints temporary demo sign-in details. Never use actual personal data. The design-only app can be launched with uvicorn app.web:app bound to loopback.

## Scope and safety

The original legacy implementation remains on the owner's machine as an inactive reference; it is intentionally not included in this initial V2 source snapshot because the baseline audit identified security defects and legacy credential placeholders. Use the V2 app and .env.v2.example, not the old main.py. No production deployment, live AI provider, verified pilot publication or MySQL/TiDB migration is approved. SQLite is for disposable tests/preview. See docs/MEMORY.md, docs/PHASES.md, docs/SECURITY.md and docs/IC-INTERVIEW-LEARNING-LIVE-2026-01.md.
