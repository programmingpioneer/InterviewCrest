import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core.http_security import BrowserSecurityMiddleware, SmallJsonBodyMiddleware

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

    def test_small_json_body_cap_counts_streamed_bytes(self):
        from fastapi import Request
        app=FastAPI()
        app.add_middleware(SmallJsonBodyMiddleware,limit=1024)
        app.add_middleware(BrowserSecurityMiddleware,base_url="https://testserver")
        @app.post("/api/v1/auth/login")
        async def receive(request:Request):
            return {"length":len(await request.body())}
        with TestClient(app,base_url="https://testserver") as c:
            headers={"Origin":"https://testserver"}
            response=c.post("/api/v1/auth/login",content=b"x"*100,headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()["length"],100)
            response=c.post("/api/v1/auth/login",content=(b"x"*600 for _ in range(2)),headers=headers)
            self.assertEqual(response.status_code,413)
            self.assertEqual(response.headers["Cache-Control"],"no-store")
            self.assertEqual(response.headers["X-Content-Type-Options"],"nosniff")


    def test_body_cap_all_api_mutations_and_early_rejection(self):
        from fastapi import Request
        app=FastAPI()
        app.add_middleware(SmallJsonBodyMiddleware,limit=1024)
        app.add_middleware(BrowserSecurityMiddleware,base_url="https://testserver")
        @app.api_route("/api/v1/learning/state",methods=["POST","PUT","PATCH","DELETE"])
        async def write(request:Request):
            return {"length":len(await request.body())}
        with TestClient(app,base_url="https://testserver") as c:
            headers={"Origin":"https://testserver"}
            for method in ("POST","PUT","PATCH","DELETE"):
                self.assertEqual(c.request(method,"/api/v1/learning/state",content=b"x"*20,headers=headers).status_code,200)
                r=c.request(method,"/api/v1/learning/state",content=(b"x"*600 for _ in range(2)),headers=headers)
                self.assertEqual(r.status_code,413)
                self.assertEqual(r.headers["Cache-Control"],"no-store")
            self.assertEqual(c.post("/api/v1/learning/state",content=b"x",headers={**headers,"Content-Length":"2000"}).status_code,413)

    def test_invalid_origin_keeps_security_headers(self):
        app=FastAPI()
        app.add_middleware(BrowserSecurityMiddleware,base_url="https://testserver")
        @app.post("/api/v1/action")
        def write():return {"ok":True}
        with TestClient(app,base_url="https://testserver") as c:
            for origin in ("https://@testserver","https://:password@testserver","https://evil.test"):
                r=c.post("/api/v1/action",headers={"Origin":origin})
                self.assertEqual(r.status_code,403)
                self.assertEqual(r.headers["X-Content-Type-Options"],"nosniff")
                self.assertEqual(r.headers["X-Frame-Options"],"DENY")

    def test_origin_rejects_explicit_port_zero_and_ambiguous_header(self):
        app=FastAPI()
        app.add_middleware(BrowserSecurityMiddleware,base_url="https://testserver")
        @app.post("/api/v1/action")
        def write():
            return {"ok":True}
        with TestClient(app,base_url="https://testserver") as c:
            for headers in ([("Origin","https://testserver:0")],
                            [("Origin","https://testserver"),("Origin","https://other.example")],
                            [("Origin","https://testserver"),("Origin","https://testserver")]):
                with self.subTest(headers=headers):
                    self.assertEqual(c.post("/api/v1/action",headers=headers).status_code,403)
            self.assertEqual(c.post("/api/v1/action",headers={"Origin":"https://testserver:443"}).status_code,200)
