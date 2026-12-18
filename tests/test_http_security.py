import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core.http_security import BrowserSecurityMiddleware

class HTTPSecurityTests(unittest.TestCase):
    def test_origin_and_headers(self):
        app=FastAPI()
        app.add_middleware(BrowserSecurityMiddleware,base_url="https://testserver")
        @app.post("/api/test")
        def write():
            return {"ok":True}
        with TestClient(app,base_url="https://testserver") as c:
            self.assertEqual(c.post("/api/test").status_code,403)
            self.assertEqual(c.post("/api/test",headers={"Origin":"https://evil.example"}).status_code,403)
            self.assertEqual(c.post("/api/test",headers={"Origin":"https://testserver:444"}).status_code,403)
            r=c.post("/api/test",headers={"Origin":"https://testserver"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["X-Frame-Options"],"DENY")
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            self.assertEqual(r.headers["X-Content-Type-Options"],"nosniff")
