"""Beta perimeter: disposable SQLite, synthetic codes and providers only."""
import os, unittest
from unittest.mock import patch
from uuid import uuid4
from tests.test_phase2_voice_routes import FakeVoice
from tests import test_guest_security_readiness as fx
from app.modules.interviews import guest
from app.db.models import GuestInterview
from fastapi.testclient import TestClient

from secrets import token_urlsafe
CODE=token_urlsafe(24)
class FakeCloud:
    cloud_plan_enabled=True
    timeout=1
    def __init__(self):self.calls=0
    async def improve_turn(self,*args):self.calls+=1;return False

class BetaAccessTests(unittest.TestCase):
    def make(self,env=None):
        p=patch.dict(os.environ,{"IC_BETA_ACCESS_CODE":CODE,"IC_ENV":"test",**(env or {})})
        p.start();self.addCleanup(p.stop)
        self.fixture=fx.GuestSecurityReadiness()
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.client=self.fixture.owner;self.factory=self.fixture.app.state.session_factory
        from app.db.models import Category
        with self.factory.begin() as db:db.add(Category(id=2,slug="general-hr",name="General Interview"))
        self.provider=FakeVoice();self.cloud=FakeCloud()
        self.fixture.app.state.guest_agents=self.cloud
        self.fixture.app.state.cloud_voice_provider=self.provider
        self.client.get("/guest/setup")
    def login(self,code=CODE):
        return self.client.post("/beta-access",data={"code":code},headers=fx.WRITE,follow_redirects=False)
    def custom(self,**updates):
        data=self.fixture.payload();data.update(role=2,custom_role="Museum Curator",live=True,cloud_consent=True,**updates)
        return self.client.post(fx.API,json=data,headers=fx.WRITE)
    def test_login_mode_guest_can_browse_but_cannot_spend_cloud_quota(self):
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
        self.assertEqual(self.client.get("/beta-access").status_code,404)
        setup=self.client.get("/guest/setup")
        self.assertIn('href="/login"',setup.text)
        self.assertNotIn("Unlock beta access",setup.text)
        self.assertEqual(self.custom().json(),{"error":"sign_in_required"})
        caps=self.client.get("/api/v1/voice/capabilities").json()
        self.assertFalse(caps["enabled"])
        self.assertEqual(caps["fallback_reason"],"sign_in_required")
        denied=self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE)
        self.assertEqual(denied.status_code,401)
        self.assertEqual(denied.json(),{"error":"sign_in_required"})
        self.assertEqual(self.provider.stt_calls+self.provider.tts_calls+self.cloud.calls,0)
        self.assertEqual(self.client.post(fx.API,json=self.fixture.payload(),headers=fx.WRITE).status_code,201)

    def test_login_mode_verified_session_unlocks_without_beta_code(self):
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":CODE})
        self.fixture.account(self.client,"login-mode")
        self.assertTrue(self.client.get("/api/v1/voice/capabilities").json()["enabled"])
        self.assertNotIn("Unlock beta access",self.client.get("/guest/setup").text)
        self.assertEqual(self.client.get("/beta-access").status_code,404)
        self.assertEqual(self.custom().status_code,201)
        self.assertEqual(self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE).status_code,200)
        self.client.cookies.delete("ic_session")
        self.client.cookies.set("ic_beta_access","invalid")
        self.assertEqual(self.custom().status_code,401)
        self.assertEqual(self.provider.tts_calls,1)

    def test_login_mode_background_grant_is_bound_and_revocable(self):
        from app.modules.auth.service import revoke_session
        from app.core.beta_access import session_allowed
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
        token=self.fixture.account(self.client,"grant-owner")
        r=self.custom();self.assertEqual(r.status_code,201)
        sid=r.json()["url"].rsplit("/",1)[-1]
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
        gate=self.fixture.app.state.beta_gate
        self.assertTrue(state["beta_cloud_grant"])
        self.assertNotIn(token,state["beta_cloud_grant"])
        self.assertTrue(session_allowed(gate,self.cloud,state,sid))
        self.assertFalse(session_allowed(gate,self.cloud,state,"other"))
        self.assertFalse(session_allowed(gate,self.cloud,{**state,"ai_owner":"user:999999"},sid))
        with self.factory.begin() as db:revoke_session(db,token)
        self.assertFalse(session_allowed(gate,self.cloud,state,sid))
        self.assertFalse(self.client.get("/api/v1/voice/capabilities").json()["enabled"])
        self.assertEqual(self.custom().status_code,401)

    def test_logout_during_hosted_transcription_discards_pending_result(self):
        from app.modules.auth.service import revoke_session
        from tests.test_phase2_voice_routes import VERSION,wav
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
        token=self.fixture.account(self.client,"voice-logout")
        sid,path=self.fixture.open(self.client)
        self.assertEqual(self.client.post(path+"/begin",json={},headers=fx.WRITE).status_code,200)
        self.assertEqual(self.client.post(path+"/turn-start",json={"index":0},headers=fx.WRITE).status_code,200)
        self.assertEqual(self.client.post(path+"/voice/consent",json={"version":VERSION,"granted":True},headers=fx.WRITE).status_code,200)
        key=uuid4().hex
        self.assertEqual(self.client.post(path+"/voice/recording-stop",json={"index":0,"duration_ms":1000,"idempotency_key":key},headers=fx.WRITE).status_code,200)
        async def inflight(*args,**kwargs):
            with self.factory.begin() as db:revoke_session(db,token)
            return {"text":"Synthetic revoked transcript","duration_ms":1000,"language":"en"}
        self.provider.transcribe=inflight
        r=self.client.post(path+"/voice/transcribe",files={"file":("test.wav",wav(),"audio/wav")},data={"index":"0","duration_ms":"1000","idempotency_key":key},headers=fx.WRITE)
        self.assertEqual(r.status_code,401)
        self.assertEqual(r.json(),{"error":"sign_in_required"})
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
            self.assertNotIn("pending_transcript",state)
            self.assertNotIn("transcript_job",state["voice"])
            self.assertFalse(state["answers"])

    def test_logout_during_hosted_preview_does_not_return_audio(self):
        from app.modules.auth.service import revoke_session
        from tests.test_phase2_voice_routes import wav
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
        token=self.fixture.account(self.client,"preview-logout")
        async def inflight(*args,**kwargs):
            with self.factory.begin() as db:revoke_session(db,token)
            return wav(),False
        self.provider.speak=inflight
        r=self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE)
        self.assertEqual(r.status_code,401)
        self.assertEqual(r.json(),{"error":"sign_in_required"})

    def test_login_mode_old_beta_cookie_is_not_login(self):
        from app.core.beta_access import BetaGate
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":CODE})
        old=BetaGate(self.fixture.app.state.otp_secret,CODE,14,"test",False)
        self.client.cookies.set("ic_beta_access",old.issue())
        self.assertEqual(self.custom().status_code,401)
        self.assertFalse(self.client.get("/api/v1/voice/capabilities").json()["enabled"])

    def test_login_mode_login_does_not_replace_cloud_consent(self):
        self.make({"IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
        self.fixture.account(self.client,"consent-check")
        data=self.fixture.payload()
        data.update(role=2,custom_role="Museum Curator",live=True,cloud_consent=False)
        r=self.client.post(fx.API,json=data,headers=fx.WRITE)
        self.assertEqual(r.status_code,201)
        sid=r.json()["url"].rsplit("/",1)[-1]
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
        self.assertFalse(state["cloud_text_consent"])
        self.assertFalse(state["live"])
        self.assertFalse(state.get("beta_cloud_grant"))
        self.assertEqual(self.cloud.calls,0)

    def test_invalid_cloud_access_mode_fails_closed(self):
        from app.core.beta_access import register_beta
        from types import SimpleNamespace
        with patch.dict(os.environ,{"IC_CLOUD_ACCESS_MODE":"invalid","IC_BETA_ACCESS_CODE":""}):
            with self.assertRaisesRegex(ValueError,"Invalid cloud access mode"):
                register_beta(SimpleNamespace(state=SimpleNamespace()))

    def test_disabled_blank_preserves_cloud_flow(self):
        self.make({"IC_BETA_ACCESS_CODE":""})
        self.assertTrue(self.client.get("/api/v1/voice/capabilities").json()["enabled"])
        self.assertEqual(self.custom().status_code,201)
    def test_unauthorized_cloud_and_reference_public_routes(self):
        self.make()
        r=self.custom()
        self.assertEqual(r.status_code,401,r.text)
        self.assertEqual(r.json(),{"error":"beta_access_required"})
        res=self.client.get("/api/v1/voice/capabilities")
        self.assertFalse(res.json()["enabled"])
        self.assertEqual(res.json()["fallback_reason"],"beta_access_required")
        for suffix,body in (("/consent",{"version":"2026-12-28","granted":True}),("/recording-stop",{"index":0,"duration_ms":1000,"idempotency_key":"abcdefgh"}),("/speak",{"index":0,"kind":"question","voice_id":"austin"})):
            res=self.client.post(fx.API+"/"+uuid4().hex+"/voice"+suffix,json=body,headers=fx.WRITE)
            self.assertEqual(res.status_code,401,res.text)
        res=self.client.post(fx.API+"/"+uuid4().hex+"/voice/transcribe",files={"file":("audio.wav",b"x","audio/wav")},headers=fx.WRITE)
        self.assertEqual(res.status_code,401,res.text)
        self.assertEqual(self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE).status_code,401)
        self.assertEqual(self.provider.stt_calls+self.provider.tts_calls+self.cloud.calls,0)
        for path in ("/","/guest/setup","/articles","/api/v1/health","/v2-static/guest.js","/beta-access"):
            self.assertEqual(self.client.get(path).status_code,200,path)
        self.assertIn('href="/beta-access"',self.client.get("/guest/setup").text)
        self.assertEqual(self.client.get("/beta-access").headers["Referrer-Policy"],"same-origin")
        self.assertEqual(self.client.get("/guest/setup").headers["Referrer-Policy"],"no-referrer")
        r=self.client.post(fx.API,json=self.fixture.payload(),headers=fx.WRITE)
        self.assertEqual(r.status_code,201,r.text)
    def test_authorized_cookie_and_tampering(self):
        self.make({"IC_BETA_ACCESS_COOKIE_DAYS":"2"})
        r=self.login()
        self.assertEqual(r.status_code,303,r.text)
        cookie=r.headers["set-cookie"]
        self.assertIn("HttpOnly",cookie);self.assertIn("Secure",cookie);self.assertIn("SameSite=strict",cookie)
        self.assertIn("Max-Age=172800",cookie);self.assertNotIn("Domain=",cookie)
        self.assertNotIn(CODE,cookie)
        self.assertTrue(self.client.get("/api/v1/voice/capabilities").json()["enabled"])
        self.assertEqual(self.custom().status_code,201)
        self.assertEqual(self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE).status_code,200)
        self.assertEqual(self.provider.tts_calls,1)
        self.client.cookies.clear()
        self.client.cookies.set("ic_beta_access","invalid")
        self.assertFalse(self.client.get("/api/v1/voice/capabilities").json()["enabled"])
    def test_wrong_code_rate_limit_and_origin(self):
        self.make()
        self.assertEqual(self.client.post("/beta-access",data={"code":CODE},headers={"Origin":"https://evil.example"}).status_code,403)
        for _ in range(5):
            r=self.login("incorrect")
            self.assertEqual(r.status_code,401,r.text)
            self.assertNotIn(CODE,r.text)
            self.assertNotIn("ic_beta_access",r.headers.get("set-cookie",""))
        self.assertEqual(self.login(CODE).status_code,429)
    def test_dev_local_exempt_unless_enforced(self):
        self.make({"IC_ENV":"development","IC_BETA_ACCESS_ENFORCE_DEV":"false"})
        self.fixture.app.state.cloud_voice_provider=None
        self.cloud.cloud_plan_enabled=False
        self.assertEqual(self.custom().status_code,201)
    def test_dev_local_enforced(self):
        self.make({"IC_ENV":"development","IC_BETA_ACCESS_ENFORCE_DEV":"true"})
        self.fixture.app.state.cloud_voice_provider=None
        self.cloud.cloud_plan_enabled=False
        self.assertEqual(self.custom().status_code,401)
    def test_curated_ai_and_expired_cookie_do_not_trigger_cloud_review(self):
        self.make()
        data=self.fixture.payload();data.update(live=True,cloud_consent=True)
        self.assertEqual(self.client.post(fx.API,json=data,headers=fx.WRITE).status_code,401)
        self.assertEqual(self.login().status_code,303)
        r=self.client.post(fx.API,json=data,headers=fx.WRITE)
        self.assertEqual(r.status_code,201,r.text)
        sid=r.json()["url"].rsplit("/",1)[-1];path=fx.API+"/"+sid
        self.client.post(path+"/begin",json={},headers=fx.WRITE)
        self.client.post(path+"/turn-start",json={"index":0},headers=fx.WRITE)
        # Preserve guest ownership; remove only the beta cookie.
        self.client.cookies.delete("ic_beta_access")
        r=self.client.post(path+"/answer",json={"index":0,"text":"I verified the counts.","capture":"voice"},headers=fx.WRITE)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.cloud.calls,0)
        with self.factory() as db:self.assertEqual(len(guest.state_of(db.get(GuestInterview,sid))["answers"]),1)

    def test_expiry_rotation_and_cross_session_grant(self):
        import secrets
        from app.core.beta_access import BetaGate
        from unittest.mock import patch
        key=secrets.token_bytes(32)
        with patch("app.core.beta_access.time.time",return_value=100000):
            gate=BetaGate(key,CODE,14,"staging",False)
            cookie=gate.issue()
            signed=gate.issue("session:a",100005)
            self.assertIsNotNone(gate.expiry(cookie))
            self.assertIsNotNone(gate.expiry(signed,"session:a"))
            self.assertIsNone(gate.expiry(signed,"session:b"))
            rotated=BetaGate(key,secrets.token_urlsafe(24),14,"staging",False)
            self.assertIsNone(rotated.expiry(cookie))
            self.assertIsNone(rotated.expiry(signed,"session:a"))
        with patch("app.core.beta_access.time.time",return_value=100006):
            self.assertIsNone(gate.expiry(signed,"session:a"))

    def test_old_or_rotated_plan_never_calls_cloud_worker(self):
        import asyncio
        from unittest.mock import AsyncMock,patch
        from app.modules.interviews.plan_worker import process_pending_plans
        self.make();self.assertEqual(self.login().status_code,303)
        r=self.custom();self.assertEqual(r.status_code,201)
        sid=r.json()["url"].rsplit("/",1)[-1]
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            self.assertTrue(state["beta_cloud_grant"])
            state.pop("beta_cloud_grant")
            item.state=guest.encoded(state);item.revision+=1
        with patch("app.modules.interviews.plan_worker.custom_questions_llm",new_callable=AsyncMock) as ai:
            asyncio.run(process_pending_plans(self.factory,self.cloud,gate=self.fixture.app.state.beta_gate))
            ai.assert_not_awaited()
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
            self.assertEqual(state["plan_status"],"ready")
            self.assertTrue(state["plan_fallback"])

    def test_beta_code_not_in_response_or_captured_logs(self):
        import io,logging
        from contextlib import redirect_stdout,redirect_stderr
        self.make()
        stream=io.StringIO();handler=logging.StreamHandler(stream);root=logging.getLogger()
        root.addHandler(handler)
        try:
            with redirect_stdout(stream),redirect_stderr(stream):
                r=self.login()
                self.assertEqual(r.status_code,303)
                self.assertNotIn(CODE,r.text)
                self.assertNotIn(CODE,r.headers["set-cookie"])
        finally:root.removeHandler(handler)
        self.assertNotIn(CODE,stream.getvalue())

    def test_staging_readyz_stays_available_without_beta_cookie(self):
        import secrets,tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import MagicMock,patch
        from sqlalchemy import create_engine
        from app.db.models import Base
        from app.db.session import build_session_factory
        from app.staging_runtime import Runtime,create_app
        self.make()
        with tempfile.TemporaryDirectory() as folder:
            engine=create_engine("sqlite:///"+(Path(folder)/"test.sqlite").as_posix())
            Base.metadata.create_all(engine)
            runtime=Runtime(SimpleNamespace(otp_secret=secrets.token_bytes(32),settings=SimpleNamespace(base_url=fx.ORIGIN)),
                engine,build_session_factory(engine),MagicMock(),None,MagicMock(),("candidate@example.com",),MagicMock())
            with patch.dict(os.environ,{"IC_ENV":"staging","IC_ENABLE_STAGING_RUNTIME":"approved-staging-only",
                "IC_LLM_PROVIDER":"","IC_VOICE_ENABLED":"false","IC_VOICE_REAL_USERS_APPROVED":"false",
                "IC_LLM_GROQ_APPROVED_FOR_REAL_USERS":"false"}),patch("app.staging_runtime.prepare_runtime",return_value=runtime),patch("app.staging_runtime.verify_runtime"):
                with TestClient(create_app(),base_url=fx.ORIGIN) as c:
                    self.assertEqual(c.get("/readyz").json(),{"status":"ready","database":True})
                    self.assertEqual(c.get("/api/v1/health").status_code,200)
                    self.assertEqual(c.get("/beta-access").status_code,200)
                    self.assertFalse(c.get("/api/v1/voice/capabilities").json()["enabled"])
                    self.assertEqual(c.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE).status_code,401)
