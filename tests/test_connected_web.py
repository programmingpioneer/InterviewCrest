import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app.connected_web import create_connected_app
from app.db.models import Base, User, utcnow
from app.db.session import build_engine
from app.core.config import Settings
from app.modules.auth.security import hash_password

class ConnectedWebTest(unittest.TestCase):
    def test_login_and_dashboard(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite"
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
            Base.metadata.create_all(engine)
            engine.dispose()
            app=create_connected_app(path,"https://testserver")
            try:
                with app.state.session_factory() as db:
                    db.add(User(email="test@example.com",name="Test",password_hash=hash_password("Test-password-123"),verified_at=utcnow()))
                    db.commit()
                with TestClient(app,base_url="https://testserver") as client:
                    self.assertEqual(client.get("/dashboard",follow_redirects=False).status_code,303)
                    self.assertIn('id="connected-login"',client.get("/login").text)
                    for route in ("/forgot-password","/reset-password"):
                        page=client.get(route)
                        self.assertEqual(page.status_code,200)
                        self.assertIn('id="recovery-form"',page.text)
                        self.assertEqual(page.headers["cache-control"],"no-store")
                    self.assertEqual(client.get("/v2-static/auth-recovery.js").status_code,200)
                    self.assertIn('id="connected-register"',client.get("/register").text)
                    self.assertIn('id="connected-verify"',client.get("/verify-email").text)
                    headers={"Origin":"https://testserver"}
                    registration=client.post("/api/v1/auth/register",json={"name":"New Candidate","email":"new@example.com","password":"Test-password-123"},headers=headers)
                    self.assertEqual(registration.status_code,202)
                    email,code=app.state.mailer.messages[-1]
                    self.assertEqual(email,"new@example.com")
                    verified=client.post("/api/v1/auth/verify",json={"email":email,"code":code,"challenge_id":registration.json()["challenge_id"]},headers=headers)
                    self.assertEqual(verified.status_code,200)
                    self.assertEqual(client.post("/api/v1/auth/login",json={"email":email,"password":"Test-password-123"},headers=headers).status_code,200)
                    client.post("/api/v1/auth/logout",headers=headers)
                    self.assertEqual(client.get("/v2-static/auth-login.js").status_code,200)
                    response=client.post("/api/v1/auth/login",json={"email":"test@example.com","password":"Test-password-123"},headers={"Origin":"https://testserver"})
                    self.assertEqual(response.status_code,200)
                    for alias in ("/dashboard", "/role-interview/dashboard"):
                        retired = client.get(alias, follow_redirects=False)
                        self.assertEqual(retired.status_code, 303)
                        self.assertEqual(retired.headers["location"], "/guest/history")
                    self.assertIn('data-destination="/"', client.get("/login").text)
                    self.assertIn('Interview History &amp; Session Archive', client.get("/guest/history").text)
                    self.assertEqual(client.get("/interview/setup",follow_redirects=False).headers["location"],"/guest/setup")
                    self.assertIn("id=\"guest-setup\"",client.get("/interview/setup").text)
                    self.assertEqual(client.get("/v2-static/connected-setup.js").status_code,200)
                    known=client.post("/api/v1/auth/forgot",json={"email":"test@example.com"},headers=headers)
                    unknown=client.post("/api/v1/auth/forgot",json={"email":"unknown@example.com"},headers=headers)
                    self.assertEqual(known.status_code,202)
                    self.assertEqual(known.json(),unknown.json())
                    email,token=app.state.mailer.resets[-1]
                    payload={"email":email,"token":token,"password":"New-password-123"}
                    self.assertEqual(client.post("/api/v1/auth/reset",json=payload,headers=headers).status_code,200)
                    self.assertEqual(client.get("/dashboard",follow_redirects=False).status_code,303)
                    self.assertEqual(client.post("/api/v1/auth/reset",json=payload,headers=headers).status_code,400)
                    self.assertEqual(client.post("/api/v1/auth/login",json={"email":email,"password":"New-password-123"},headers=headers).status_code,200)
                    settings=client.get("/settings")
                    self.assertEqual(settings.status_code,200)
                    self.assertNotIn("/v2-static/dashboard.js",settings.text)
                    self.assertIn("/v2-static/stitch-profile.js",settings.text)
                    self.assertIn('id="profile-signout"',settings.text)
                    self.assertEqual(client.get("/v2-static/stitch-profile.js").status_code,200)
                    self.assertEqual(client.post("/api/v1/auth/logout",headers={"Origin":"https://testserver"}).status_code,200)
                    self.assertEqual(client.get("/dashboard",follow_redirects=False).status_code,303)
            finally:
                app.state.engine.dispose()
