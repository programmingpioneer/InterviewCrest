import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base

CODES=(400,401,403,404,408,429,500,501,502,503,504,505)


class ErrorStateTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/"qa.sqlite"
        engine=create_engine("sqlite:///"+path.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(path,"https://testserver");self.addCleanup(app.state.engine.dispose)
        # Test-only fault injection; none of these endpoints are production routes.
        @app.get("/qa-error/{code}")
        def error(code:int):
            raise HTTPException(code,"fixture-secret-diagnostic",headers={"Retry-After":"60"} if code==429 else None)
        @app.get("/api/qa-error")
        def api_error():
            raise HTTPException(503,"fixture-api-detail")
        @app.get("/qa-crash")
        def crash():
            raise RuntimeError("fixture-private-stack")
        self.client=TestClient(app,base_url="https://testserver",raise_server_exceptions=False)
        self.addCleanup(self.client.close)

    def test_html_statuses_keep_error_code_and_safe_navigation(self):
        for code in CODES:
            with self.subTest(code=code):
                r=self.client.get(f"/qa-error/{code}",headers={"Accept":"text/html"})
                self.assertEqual(r.status_code,code)
                self.assertIn("text/html",r.headers["content-type"])
                self.assertIn(f"HTTP {code}",r.text)
                self.assertIn("ic-error-card",r.text)
                self.assertIn("no-store",r.headers["cache-control"])
                self.assertIn("noindex",r.headers["x-robots-tag"])
                self.assertNotIn("fixture-secret-diagnostic",r.text)
                self.assertIn('href="/"',r.text)
                self.assertIn("ic-error-footer",r.text)
                if code==429:self.assertEqual(r.headers["retry-after"],"60")

    def test_real_404_and_unhandled_crash(self):
        for path,code in (("/no-such-page-for-qa",404),("/qa-crash",500)):
            r=self.client.get(path,headers={"Accept":"text/html"})
            self.assertEqual(r.status_code,code)
            self.assertIn("ic-error-card",r.text)
            self.assertNotIn("fixture-private-stack",r.text)
            self.assertEqual(r.headers["cache-control"],"no-store")

    def test_api_and_static_keep_original_response_type(self):
        r=self.client.get("/api/qa-error",headers={"Accept":"text/html"})
        self.assertEqual(r.status_code,503)
        self.assertEqual(r.json(),{"detail":"fixture-api-detail"})
        r=self.client.get("/v2-static/no-such-file.js",headers={"Accept":"text/html"})
        self.assertEqual(r.status_code,404)
        self.assertNotIn("ic-error-card",r.text)
