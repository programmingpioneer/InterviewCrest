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


class HSTSTests(unittest.TestCase):
    origin = "https://interviewcrest-staging.onrender.com"
    header = "strict-transport-security"

    def app(self):
        from fastapi.responses import HTMLResponse
        from starlette.middleware.trustedhost import TrustedHostMiddleware
        app = FastAPI()
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["interviewcrest-staging.onrender.com"])
        app.add_middleware(BrowserSecurityMiddleware, base_url=self.origin)

        @app.get("/")
        def page():
            return HTMLResponse("<p>InterviewCrest</p>")

        @app.post("/api/v1/action")
        def action():
            return {"ok": True}
        return app

    def test_https_default_hsts_and_existing_security_headers(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {}, clear=True):
            with TestClient(self.app(), base_url=self.origin) as c:
                r = c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get(self.header), "max-age=300")
        self.assertIn("default-src 'self'", r.headers["content-security-policy"])
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")
        self.assertEqual(r.headers["referrer-policy"], "no-referrer")
        self.assertEqual(r.headers["permissions-policy"], "camera=(), geolocation=(), microphone=()")
        self.assertEqual(r.headers["x-frame-options"], "DENY")

    def test_plain_http_ignores_untrusted_forwarded_proto(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {}, clear=True):
            with TestClient(self.app(), base_url=self.origin.replace("https:", "http:")) as c:
                for headers in ({}, {"X-Forwarded-Proto": "https"}):
                    r = c.get("/", headers=headers)
                    self.assertEqual(r.status_code, 200)
                    self.assertNotIn(self.header, r.headers)

    def test_env_override_is_exact_and_never_adds_subdomains_preload(self):
        from unittest.mock import patch
        for seconds in ("0", "1800", "31536000"):
            with self.subTest(seconds=seconds), patch.dict("os.environ", {"IC_HSTS_MAX_AGE_SECONDS": seconds}, clear=True):
                with TestClient(self.app(), base_url=self.origin) as c:
                    self.assertEqual(c.get("/").headers.get(self.header), "max-age=" + seconds)

    def test_invalid_hsts_configuration_fails_closed(self):
        from unittest.mock import patch
        for invalid in ("", "-1", "300; includeSubDomains", "31536001", "3.5"):
            with self.subTest(invalid=invalid), patch.dict("os.environ", {"IC_HSTS_MAX_AGE_SECONDS": invalid}, clear=True):
                with self.assertRaisesRegex(ValueError, "IC_HSTS_MAX_AGE_SECONDS"):
                    with TestClient(self.app(), base_url=self.origin):
                        pass

    def test_origin_rejection_and_trusted_host_guard_remain(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {}, clear=True):
            with TestClient(self.app(), base_url=self.origin) as c:
                invalid_origin = c.post("/api/v1/action", headers={"Origin": "https://untrusted.example"})
                self.assertEqual(invalid_origin.status_code, 403)
                self.assertEqual(invalid_origin.headers.get(self.header), "max-age=300")
                self.assertEqual(invalid_origin.headers["x-content-type-options"], "nosniff")
                # Existing ASGI TrustedHostMiddleware rejects GET with status 400;
                # Render's edge rejects the same invalid Host with 403.
                self.assertEqual(c.get("/", headers={"Host": "untrusted.example"}).status_code, 400)
                self.assertEqual(c.post("/api/v1/action", headers={"Host": "untrusted.example", "Origin": "https://untrusted.example"}).status_code, 403)
