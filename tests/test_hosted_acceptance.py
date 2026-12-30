"""Disposable flags-OFF/consented mock checks; never use actual provider credentials."""
import asyncio
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import io
import logging
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.db.models import Base
from app.db.session import build_session_factory
from app.integrations import guest_agents as agents
from app.integrations.groq_voice import GroqVoice, VoiceUnavailable
from app.staging_runtime import Runtime, RuntimeConfigError, create_app
from tests import test_beta_access as beta
from tests import test_guest_security_readiness as guest_fixture
from tests import test_phase2_voice_routes as voice

@contextmanager
def logs():
    """Capture output including formatted exception traces without printing canaries."""
    stream=io.StringIO()
    handler=logging.StreamHandler(stream)
    root=logging.getLogger()
    server=logging.getLogger("uvicorn.error")
    levels=(root.level,server.level)
    original_propagate=server.propagate
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    server.setLevel(logging.INFO)
    server.propagate=True
    try:
        with redirect_stdout(stream),redirect_stderr(stream):
            yield stream
    finally:
        root.removeHandler(handler)
        root.setLevel(levels[0])
        server.setLevel(levels[1])
        server.propagate=original_propagate

class HostedAcceptanceTests(unittest.TestCase):
    def fixture(self):
        f=guest_fixture.GuestSecurityReadiness()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f

    def test_legal_and_help_disclosures_render_on_active_pages(self):
        f=self.fixture()
        for path,phrases in {
            "/privacy":["Groq", "Zero Data Retention", "usage metadata", "not store raw audio", "versioned", "withdraw"],
            "/terms":["not a calibrated competency score", "limited beta", "50 seconds", "not hiring decisions"],
            "/cookies":["beta access cookie", "host-only"],
            "/help":["Groq", "usage metadata", "request account deletion", "limited beta"],
        }.items():
            with self.subTest(path=path):
                res=f.owner.get(path)
                self.assertEqual(res.status_code,200)
                for phrase in phrases:
                    self.assertIn(phrase.casefold(),res.text.casefold())

    def test_separate_consent_copy_and_beta_link_on_configure_and_live(self):
        f=beta.BetaAccessTests()
        f.make()
        self.addCleanup(f.doCleanups)
        setup=f.client.get("/guest/setup")
        self.assertIn('href="/beta-access"',setup.text)
        self.assertIn("Groq",setup.text)
        self.assertIn("separate consent",setup.text)
        self.assertIn("usage metadata",setup.text)
        self.assertNotIn('name="cloud_consent" value="yes" checked',setup.text)
        self.assertEqual(f.login().status_code,303)
        sid=f.fixture.open()
        page=f.client.get("/guest/studio/"+sid[0])
        self.assertEqual(page.status_code,200)
        self.assertIn("versioned consent",page.text)
        self.assertIn("Stop hosted voice",page.text)
        self.assertIn("usage metadata",page.text)

    def test_beta_gate_with_all_cloud_adapters_off_is_still_fail_closed(self):
        f=beta.BetaAccessTests()
        f.make()
        self.addCleanup(f.doCleanups)
        f.fixture.app.state.guest_agents=None
        f.fixture.app.state.cloud_voice_provider=None
        with logs() as captured:
            self.assertEqual(f.login("incorrect").status_code,401)
            denied=f.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=guest_fixture.WRITE)
            self.assertEqual(denied.status_code,401)
            self.assertEqual(denied.json(),{"error":"beta_access_required"})
            logged=f.login()
            self.assertEqual(logged.status_code,303)
            cookie=logged.headers["set-cookie"]
            self.assertTrue(all(x in cookie for x in ("HttpOnly","Secure","SameSite=strict")))
            self.assertNotIn("Domain=",cookie)
            self.assertFalse(beta.CODE in cookie)
            cap=f.client.get("/api/v1/voice/capabilities").json()
            self.assertFalse(any(cap[x] for x in ("enabled","stt_ready","tts_ready")))
            self.assertEqual(f.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=guest_fixture.WRITE).status_code,503)
        self.assertFalse(beta.CODE in captured.getvalue(),"Beta code found in captured logs")
        self.assertFalse(f.client.cookies.get("ic_beta_access") in captured.getvalue(),"Beta cookie found in captured logs")
        self.assertEqual(f.provider.stt_calls+f.provider.tts_calls+f.cloud.calls,0)

    def test_hosted_voice_withdrawal_preserves_prior_answer_and_blocks_audio(self):
        f=voice.VoiceRouteTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        sid,path=f.start()
        key=uuid4().hex
        self.assertEqual(f.stop(path,key).status_code,200)
        transcript=f.transcribe(path,key)
        self.assertEqual(transcript.status_code,200)
        saved=f.client.post(path+"/answer",json={"index":0,"text":"fixture","capture":"voice",
            "pending_transcript_id":transcript.json()["pending_transcript_id"]},headers=guest_fixture.WRITE)
        self.assertEqual(saved.status_code,200)
        before=f.data(sid)["answers"]
        self.assertEqual(f.client.post(path+"/voice/consent",json={"version":voice.VERSION,"granted":False},headers=guest_fixture.WRITE).status_code,200)
        self.assertEqual(f.stop(path,uuid4().hex,index=1).status_code,403)
        self.assertEqual(f.transcribe(path,uuid4().hex,index=1).status_code,403)
        self.assertEqual(f.client.post(path+"/voice/speak",json={"index":1,"kind":"question","voice_id":"austin"},headers=guest_fixture.WRITE).status_code,403)
        self.assertEqual(f.data(sid)["answers"],before)
        self.assertEqual(f.provider.stt_calls,1)
        self.assertEqual(f.provider.tts_calls,0)

    def test_provider_log_redaction_with_mocked_failures(self):
        key=secrets.token_urlsafe(24)
        canary="fixture-answer-"+uuid4().hex
        email="fixture-"+uuid4().hex+"@example.invalid"
        raw_audio=("fixture-audio-"+uuid4().hex).encode()
        async def exercise(factory):
            cloud=agents.CloudAgents("groq","openai/gpt-oss-20b",key,quota=lambda *a:True,
                transport=httpx.MockTransport(lambda r:httpx.Response(429,json={"error":canary})))
            with agents.owner_scope(email):
                self.assertIsNone(await cloud.run("prepare",{"context":canary},agents.PreparedOpeningChoice))
            speech=GroqVoice(factory,secrets.token_bytes(32),key)
            speech._transport=httpx.MockTransport(lambda r:httpx.Response(400,json={"error":canary}))
            with self.assertRaises(VoiceUnavailable) as exc:
                await speech.transcribe(raw_audio,"audio/wav",email,1)
            self.assertFalse(canary in str(exc.exception))
        with tempfile.TemporaryDirectory() as folder:
            engine=create_engine("sqlite:///"+(Path(folder)/"logs.sqlite").as_posix())
            Base.metadata.create_all(engine)
            try:
                from app.core.operational_safety import SafeEvents
                with patch.dict(os.environ,{},clear=True),patch("app.core.operational_safety.events",SafeEvents()),logs() as captured:
                    asyncio.run(exercise(build_session_factory(engine)))
                output=captured.getvalue()
                self.assertIn("category=llm code=provider_cooldown status=429",output)
                self.assertFalse(any(x in output for x in (key,canary,email,raw_audio.decode())),"Sensitive synthetic provider data appeared in logs")
            finally:
                engine.dispose()

    def runtime(self, folder):
        engine=create_engine("sqlite:///"+(Path(folder)/"startup.sqlite").as_posix())
        Base.metadata.create_all(engine)
        return Runtime(SimpleNamespace(otp_secret=secrets.token_bytes(32),settings=SimpleNamespace(base_url=guest_fixture.ORIGIN)),
            engine,build_session_factory(engine),MagicMock(),None,MagicMock(),("fixture@example.com",),MagicMock())

    def test_startup_reports_flags_off_without_secrets(self):
        dummy=secrets.token_urlsafe(24)
        with tempfile.TemporaryDirectory() as folder:
            runtime=self.runtime(folder)
            env={"IC_ENV":"staging","IC_ENABLE_STAGING_RUNTIME":"approved-staging-only","IC_LLM_PROVIDER":"",
                 "IC_LLM_API_KEY":dummy,"IC_VOICE_API_KEY":dummy,"IC_VOICE_ENABLED":"false",
                 "IC_VOICE_REAL_USERS_APPROVED":"false","IC_LLM_GROQ_APPROVED_FOR_REAL_USERS":"false"}
            with patch.dict(os.environ,env,clear=True),patch("app.staging_runtime.prepare_runtime",return_value=runtime),patch("app.staging_runtime.verify_runtime"),logs() as captured:
                with TestClient(create_app(),base_url=guest_fixture.ORIGIN) as c:
                    self.assertEqual(c.get("/readyz").status_code,200)
                    cap=c.get("/api/v1/voice/capabilities").json()
                    self.assertFalse(any(cap[k] for k in ("enabled","stt_ready","tts_ready")))
            self.assertIn("cloud_llm=off hosted_voice=off",captured.getvalue())
            self.assertFalse(dummy in captured.getvalue(),"Synthetic key found in startup logs")

    def test_startup_unexpected_exception_redacted_without_cause_trace(self):
        marker=secrets.token_urlsafe(24)
        with tempfile.TemporaryDirectory() as folder:
            runtime=self.runtime(folder)
            with patch.dict(os.environ,{"IC_ENABLE_STAGING_RUNTIME":"approved-staging-only"},clear=True),patch("app.staging_runtime.prepare_runtime",return_value=runtime),patch("app.staging_runtime.verify_runtime"),patch("app.staging_runtime.build_staging_product",side_effect=RuntimeError(marker)):
                with self.assertRaises(RuntimeConfigError) as exc:
                    create_app()
            import traceback
            presented="".join(traceback.format_exception(exc.exception))
            self.assertFalse(marker in presented,"Synthetic secret found in startup exception")

    def test_startup_configured_provider_logs_only_fixed_names(self):
        from fastapi import FastAPI
        marker=secrets.token_urlsafe(24)
        with tempfile.TemporaryDirectory() as folder:
            runtime=self.runtime(folder)
            env={"IC_ENV":"staging","IC_ENABLE_STAGING_RUNTIME":"approved-staging-only",
                 "IC_LLM_PROVIDER":"groq","IC_LLM_API_KEY":marker,"IC_VOICE_API_KEY":marker}
            try:
                with patch.dict(os.environ,env,clear=True),patch("app.staging_runtime.prepare_runtime",return_value=runtime),patch("app.staging_runtime.verify_runtime"),patch("app.staging_runtime.build_staging_product",return_value=FastAPI()),patch("app.integrations.guest_agents.configured_agents",return_value=SimpleNamespace(provider="groq")),patch("app.integrations.guest_agents.build_cloud_quota"),patch("app.integrations.groq_voice.configure_voice",return_value=object()),logs() as captured:
                    create_app()
                self.assertIn("cloud_llm=groq hosted_voice=groq",captured.getvalue())
                self.assertFalse(marker in captured.getvalue(),"Synthetic key found in startup logs")
            finally:
                runtime.close()

    def test_readonly_owner_probe_with_mock_transport(self):
        from scripts.check_hosted_staging_readonly import check,ORIGIN,HSTS
        for configured in (False,True):
            def reply(req):
                self.assertEqual(req.method,"GET")
                self.assertEqual(req.url.host,"interviewcrest-staging.onrender.com")
                headers={"strict-transport-security":HSTS,"content-security-policy":"default-src 'self'",
                         "x-content-type-options":"nosniff","referrer-policy":"no-referrer","permissions-policy":"camera=()"}
                if req.url.scheme=="http":
                    return httpx.Response(301,headers={"Location":ORIGIN+"/"})
                if req.headers.get("Host")=="untrusted.example.invalid":
                    return httpx.Response(403)
                if req.url.path=="/readyz":
                    return httpx.Response(200,headers=headers,json={"status":"ready","database":True})
                if req.url.path=="/api/v1/voice/capabilities":
                    return httpx.Response(200,headers=headers,json={"enabled":False,"stt_ready":False,"tts_ready":False,
                        "fallback_reason":"beta_access_required" if configured else "disabled"})
                if req.url.path=="/beta-access":
                    return httpx.Response(200 if configured else 404,headers=headers)
                return httpx.Response(200,headers=headers,text="fixture")
            with httpx.Client(transport=httpx.MockTransport(reply),follow_redirects=False) as c:
                evidence=check(c,configured)
                self.assertTrue(all(evidence.values()),evidence)
                self.assertFalse(check(c,not configured)["beta_access"])
