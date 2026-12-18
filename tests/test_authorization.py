import unittest
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import update
from app.main import create_app
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import Base,User,utcnow
from app.modules.auth.service import issue_session,revoke_session
from app.modules.admin.router import router

class AuthorizationTests(unittest.TestCase):
    def test_admin_access(self):
        with tempfile.TemporaryDirectory() as d:
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+Path(d,"auth.db").as_posix()))
            try:
                Base.metadata.create_all(engine)
                with Session(engine) as db:
                    candidate=User(email="candidate@example.com",name="Candidate",password_hash="dummy",verified_at=utcnow())
                    admin=User(email="admin@example.com",name="Admin",password_hash="dummy",role="admin",verified_at=utcnow())
                    db.add_all([candidate,admin]); db.flush()
                    candidate_token=issue_session(db,candidate)
                    admin_token=issue_session(db,admin)
                    admin_id=admin.id
                    db.commit()
                app=create_app()
                app.state.session_factory=build_session_factory(engine)
                app.include_router(router,prefix="/api/v1")
                with TestClient(app,base_url="https://testserver") as c:
                    path="/api/v1/admin/access"
                    self.assertEqual(c.get(path).status_code,401)
                    c.cookies.set("ic_session",candidate_token)
                    self.assertEqual(c.get(path,headers={"X-Role":"admin"}).status_code,403)
                    c.cookies.set("ic_session",admin_token)
                    self.assertEqual(c.get(path).status_code,200)
                    with Session(engine) as db:
                        db.execute(update(User).where(User.id==admin_id).values(role="candidate"))
                        db.commit()
                    self.assertEqual(c.get(path).status_code,403)
                    with Session(engine) as db:
                        revoke_session(db,admin_token); db.commit()
                    self.assertEqual(c.get(path).status_code,401)
            finally:
                engine.dispose()
