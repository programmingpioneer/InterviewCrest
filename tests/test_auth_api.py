import unittest
import secrets
import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app
from app.core.config import Settings
from app.db.session import build_engine, build_session_factory
from app.db.models import Base
from app.modules.auth.router import router
from app.integrations.mail import TestMailer

class AuthAPITests(unittest.TestCase):
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+Path(d,"test.db").as_posix()))
            try:
                Base.metadata.create_all(engine)
                app=create_app()
                app.include_router(router,prefix="/api/v1")
                from app.modules.auth.recovery_router import router as recovery_router
                app.include_router(recovery_router,prefix="/api/v1")
                app.state.session_factory=build_session_factory(engine)
                app.state.otp_secret=secrets.token_bytes(32)
                app.state.mailer=TestMailer()
                with TestClient(app,base_url="https://testserver") as c:
                    p="/api/v1/auth/"
                    rejected=c.post(p+"register",json={"name":"Test","email":"test@example.com","password":"private"})
                    self.assertEqual(rejected.status_code,422)
                    self.assertNotIn("private",rejected.text)
                    rejected=c.post(p+"reset",json={"email":"test@example.com","password":"private","token":"fictional-test-token"})
                    self.assertEqual(rejected.status_code,422)
                    self.assertNotIn("private",rejected.text)
                    self.assertNotIn("fictional-test-token",rejected.text)
                    credentials={"email":"test@example.com","password":"long password 123"}
                    r=c.post(p+"register",json={**credentials,"name":"Test"})
                    self.assertEqual(r.status_code,202)
                    cid=r.json()["challenge_id"]
                    self.assertRegex(cid,r"^[0-9a-f]{64}$")
                    self.assertEqual(c.post(p+"login",json=credentials).status_code,401)
                    old_code=app.state.mailer.messages[0][1]
                    # Mailbox owner can replace an attacker's unverified registration.
                    owner_credentials={**credentials,"password":"owner chosen password 456"}
                    renewal=c.post(p+"register",json={**owner_credentials,"name":"Mailbox Owner"})
                    self.assertEqual(set(renewal.json()),set(r.json()))
                    self.assertRegex(renewal.json()["challenge_id"],r"^[0-9a-f]{64}$")
                    self.assertNotEqual(renewal.json()["challenge_id"],cid)
                    self.assertEqual(len(app.state.mailer.messages),2)
                    new_code=app.state.mailer.messages[-1][1]
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":cid,"code":new_code}).status_code,400)
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":cid,"code":old_code}).status_code,400)
                    renewed=c.post(p+"register",json={**owner_credentials,"name":"Mailbox Owner"})
                    self.assertEqual(renewed.status_code,202)
                    self.assertNotEqual(renewed.json()["challenge_id"],cid)
                    self.assertEqual(renewed.json()["expires_in"],600)
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":cid,"code":old_code}).status_code,400)
                    cid=renewed.json()["challenge_id"]
                    code=app.state.mailer.messages[-1][1]
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":cid,"code":code}).status_code,200)
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":cid,"code":code}).status_code,400)
                    # Verified accounts cannot be overwritten by another signup.
                    duplicate=c.post(p+"register",json={**credentials,"name":"Attacker"}).json()
                    self.assertEqual(set(duplicate),set(r.json()))
                    self.assertRegex(duplicate["challenge_id"],r"^[0-9a-f]{64}$")
                    self.assertNotEqual(duplicate["challenge_id"],cid)
                    self.assertEqual(c.post(p+"verify",json={"email":credentials["email"],"challenge_id":duplicate["challenge_id"],"code":code}).status_code,400)
                    self.assertEqual(c.post(p+"login",json=credentials).status_code,401)
                    credentials=owner_credentials
                    r=c.post(p+"login",json=credentials)
                    self.assertEqual(r.status_code,200)
                    self.assertEqual(c.get(p+"me").json()["name"],"Mailbox Owner")
                    self.assertIn("HttpOnly",r.headers["set-cookie"])
                    self.assertIn("Secure",r.headers["set-cookie"])
                    self.assertEqual(c.get(p+"me").json()["role"],"candidate")
                    original=c.cookies.get("ic_session")
                    self.assertEqual(c.post(p+"login",json=credentials).status_code,200)
                    self.assertNotEqual(c.cookies.get("ic_session"),original)
                    from app.modules.auth.service import resolve_session
                    with app.state.session_factory() as db:
                        self.assertIsNone(resolve_session(db,original))
                    c.cookies.set("ic_guest","x"*43,domain="testserver.local",path="/")
                    self.assertEqual(c.cookies.get("ic_guest"),"x"*43)
                    logout=c.post(p+"logout")
                    self.assertEqual(logout.status_code,200)
                    deleted=[x for x in logout.headers.get_list("set-cookie") if x.startswith("ic_guest=")]
                    self.assertEqual(len(deleted),1)
                    self.assertIn("Max-Age=0",deleted[0])
                    self.assertIn("Path=/",deleted[0])
                    self.assertIn("Secure",deleted[0])
                    self.assertIn("HttpOnly",deleted[0])
                    self.assertIn("SameSite=strict",deleted[0])
                    self.assertEqual(c.get(p+"me").status_code,401)

                    # Race verification of old credentials against a fresh
                    # registration for the same mailbox. Either order may
                    # win; there must never be a verified replacement password
                    # without the replacement challenge.
                    from concurrent.futures import ThreadPoolExecutor
                    from threading import Barrier
                    from sqlalchemy import select
                    from app.db.models import User
                    from app.modules.auth.security import verify_password
                    email="race@example.com"
                    old_password="previous test password"
                    new_password="replacement test password"
                    initial=c.post(p+"register",json={"name":"Race Old","email":email,"password":old_password}).json()
                    old_code=app.state.mailer.messages[-1][1]
                    start=Barrier(2)
                    def verify_old():
                        start.wait()
                        return c.post(p+"verify",json={"email":email,"challenge_id":initial["challenge_id"],"code":old_code})
                    def register_new():
                        start.wait()
                        return c.post(p+"register",json={"name":"Race New","email":email,"password":new_password})
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        a,b=pool.submit(verify_old),pool.submit(register_new)
                        old_result,new_result=a.result(timeout=15),b.result(timeout=15)
                    self.assertEqual(new_result.status_code,202)
                    with app.state.session_factory() as db:
                        user=db.scalar(select(User).where(User.email==email))
                        if old_result.status_code==200:
                            self.assertIsNotNone(user.verified_at)
                            self.assertTrue(verify_password(old_password,user.password_hash))
                            self.assertFalse(verify_password(new_password,user.password_hash))
                        else:
                            self.assertEqual(old_result.status_code,400)
                            self.assertIsNone(user.verified_at)
                            self.assertTrue(verify_password(new_password,user.password_hash))
                            self.assertFalse(verify_password(old_password,user.password_hash))
                    if old_result.status_code==400:
                        fresh_code=app.state.mailer.messages[-1][1]
                        self.assertEqual(c.post(p+"verify",json={"email":email,"challenge_id":new_result.json()["challenge_id"],"code":fresh_code}).status_code,200)
            finally:
                engine.dispose()
