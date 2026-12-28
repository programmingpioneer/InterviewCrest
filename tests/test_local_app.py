import unittest
import tempfile
from pathlib import Path
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from app.db.models import Base
from app.local_app import create_local_app

class LocalAppTests(unittest.TestCase):
    def test_integrated_security(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d,"local.db")
            engine=create_engine("sqlite:///"+path.as_posix())
            Base.metadata.create_all(engine); engine.dispose()
            app=create_local_app(path,"https://testserver")
            try:
                with TestClient(app,base_url="https://testserver") as c:
                    endpoint="/api/v1/auth/login"
                    data={"email":"missing@example.com","password":"invalid password"}
                    self.assertEqual(c.post(endpoint,json=data).status_code,403)
                    for _ in range(5):
                        self.assertEqual(c.post(endpoint,json=data,headers={"Origin":"https://testserver"}).status_code,401)
                    self.assertEqual(c.post(endpoint,json=data,headers={"Origin":"https://testserver"}).status_code,429)
                    self.assertEqual(c.get("/api/v1/admin/access").status_code,401)
            finally:
                app.state.engine.dispose()


    def test_local_factory_rejects_production_and_foreign_hosts(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            path=Path(d,"local.db")
            engine=create_engine("sqlite:///"+path.as_posix())
            Base.metadata.create_all(engine);engine.dispose()
            with patch.dict("os.environ",{"IC_ENV":"production"}):
                with self.assertRaises((RuntimeError,ValueError)):create_local_app(path,"https://testserver")
            with self.assertRaises(ValueError):create_local_app(path,"https://untrusted.example")
            app=create_local_app(path,"https://testserver")
            try:
                with TestClient(app,base_url="https://testserver") as c:
                    self.assertEqual(c.get("/api/v1/health").status_code,200)
                    self.assertEqual(c.get("/api/v1/health",headers={"Host":"evil.example"}).status_code,400)
            finally:app.state.engine.dispose()
