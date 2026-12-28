"""Run disposable connected guest practice locally on port 8777."""
import argparse
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from sqlalchemy import create_engine, select
import uvicorn

from app.connected_web import create_connected_app
from app.main import require_local_release
from app.db.models import Base, Category, CandidateWorkspaceProfile, WorkspaceSharedSession, ArticleHelpful, SupportRequest
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

ORIGIN = "http://localhost:8777"


def main():
    require_local_release()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-disposable-db", type=Path)
    args = parser.parse_args()
    database = args.reuse_disposable_db
    if database is not None:
        database = database.resolve()
        if (database.name != "guest.sqlite" or not database.parent.name.startswith("ic-guest-")
                or database.parent.parent != Path(gettempdir()).resolve() or not database.is_file()):
            parser.error("Reuse requires an existing guest.sqlite in an ic-guest temporary directory.")
    with (nullcontext(database.parent) if database else TemporaryDirectory(prefix="ic-guest-")) as folder:
        if database is None:
            database = Path(folder) / "guest.sqlite"
            engine = create_engine("sqlite:///" + database.as_posix())
            Base.metadata.create_all(engine)
            engine.dispose()
        if args.reuse_disposable_db is not None:
            # Explicit additive local-only migration for existing preview files.
            # No production factory performs schema writes.
            engine = create_engine('sqlite:///'+database.as_posix())
            try:
                CandidateWorkspaceProfile.__table__.create(engine,checkfirst=True)
                WorkspaceSharedSession.__table__.create(engine,checkfirst=True)
                ArticleHelpful.__table__.create(engine,checkfirst=True)
                SupportRequest.__table__.create(engine,checkfirst=True)
            finally: engine.dispose()
        app = create_connected_app(database, ORIGIN, allow_loopback_preview_http=True)
        app.state.disposable_guest_preview = True
        # Explicit loopback preview adapter only. Staging remains disabled until
        # a portable speech provider and runtime configuration are approved.
        from app.integrations.studio_voice import WindowsStudioVoice, VoiceUnavailable
        try:
            app.state.studio_voice_provider = WindowsStudioVoice()
            print("Local studio voices ready",flush=True)
        except VoiceUnavailable:
            print("Studio voice adapter unavailable; device voices remain available",flush=True)
        try:
            with app.state.session_factory.begin() as db:
                existing = set(db.scalars(select(Category.slug)))
                db.add_all(Category(slug=slug, name=name) for slug, name in GUEST_ROLE_NAMES.items() if slug not in existing)
            print(f"Guest practice preview: {ORIGIN}/", flush=True)
            if app.state.guest_agents:
                print(f"Local Ollama model: {app.state.guest_agents.model}", flush=True)
            print("Disposable data. Use an @example.com test address for in-browser verification.", flush=True)
            uvicorn.run(app, host="127.0.0.1", port=8777, proxy_headers=False, access_log=False)
        finally:
            app.state.engine.dispose()


if __name__ == "__main__":
    main()
