import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base

class ErrorScreenTests(unittest.TestCase):
    def test_disposable_404_500_html_and_api_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"errors.sqlite"
            e=create_engine("sqlite:///"+p.as_posix());Base.metadata.create_all(e);e.dispose()
            app=create_connected_app(p,"https://testserver")
            @app.get("/__qa500")
            def broken():raise RuntimeError("synthetic internal detail never visible")
            @app.get("/api/v1/__qa500")
            def broken_api():raise RuntimeError("synthetic internal detail never visible")
            try:
                with TestClient(app,base_url="https://testserver",raise_server_exceptions=False) as c:
                    for path,code in [("/missing-qa-page",404),("/__qa500",500)]:
                        r=c.get(path,headers={"Accept":"text/html"})
                        self.assertEqual(r.status_code,code)
                        self.assertIn("text/html",r.headers["Content-Type"])
                        self.assertIn("no-store",r.headers["Cache-Control"])
                        self.assertIn("noindex",r.text)
                        self.assertNotIn("synthetic internal detail",r.text)
                        self.assertIn('href="/"',r.text)
                        self.assertEqual(r.headers.get("X-Frame-Options"),"DENY")
                    r=c.get("/api/v1/__qa500")
                    self.assertEqual(r.status_code,500)
                    self.assertEqual(r.json(),{"detail":"Internal server error"})
                    self.assertEqual(r.headers.get("Cache-Control"),"no-store")
            finally:app.state.engine.dispose()
if __name__=="__main__":unittest.main()
