"""Bounded admission and private operational diagnostics, no external services."""
import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
import httpx
from fastapi import FastAPI
from app.connected_web import create_connected_app
from app.db.models import Base


class SafeCrashTests(unittest.TestCase):
    def test_unhandled_error_is_sanitized_before_server_logging(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"safe.sqlite"
            engine=create_engine("sqlite:///"+path.as_posix())
            Base.metadata.create_all(engine);engine.dispose()
            app=create_connected_app(path,"https://testserver")
            self.addCleanup(app.state.engine.dispose)
            marker="synthetic private exception detail"
            @app.get("/api/v1/qa-crash")
            def crash():raise RuntimeError(marker)
            with TestClient(app,base_url="https://testserver",raise_server_exceptions=True) as client:
                with self.assertLogs("app.core.operational_safety",level="WARNING") as logs:
                    r=client.get("/api/v1/qa-crash?context=synthetic-private-query")
                self.assertEqual(r.status_code,500)
                self.assertEqual(r.json(),{"detail":"Internal server error"})
                self.assertEqual(r.headers["cache-control"],"no-store")
                self.assertEqual(r.headers["x-frame-options"],"DENY")
                self.assertIn("status=500"," ".join(logs.output))
                self.assertNotIn(marker," ".join(logs.output)+r.text)
                self.assertNotIn("synthetic-private-query"," ".join(logs.output))
                self.assertNotIn("/api/v1/qa-crash"," ".join(logs.output))
            app.state.engine.dispose()


    def test_staging_error_boundary_is_active_with_strict_testclient(self):
        from tests import test_staging_workspace_media as fixture
        f=fixture.WorkspaceMediaTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        @f.app.get("/api/v1/qa-provider-crash")
        def crash():raise RuntimeError("synthetic connection details")
        with self.assertLogs("app.core.operational_safety",level="WARNING") as logs:
            r=f.client.get("/api/v1/qa-provider-crash")
        self.assertEqual(r.status_code,500)
        self.assertIn("status=500"," ".join(logs.output))
        self.assertNotIn("synthetic connection details",r.text+" ".join(logs.output))
        self.assertEqual(r.headers["strict-transport-security"],"max-age=300")


class OperationalAdmissionTests(unittest.IsolatedAsyncioTestCase):
    async def test_large_upload_admission_is_fail_fast_and_released(self):
        from app.core.operational_safety import OperationalSafetyMiddleware
        app=FastAPI()
        entered=asyncio.Event()
        resume=asyncio.Event()
        calls=[]
        @app.post("/api/v1/guest-interviews/{identifier}/voice/transcribe")
        async def upload(identifier:str):
            calls.append(identifier);entered.set();await resume.wait()
            return {"ok":True}
        app.add_middleware(OperationalSafetyMiddleware,large_uploads=1)
        path="/api/v1/guest-interviews/"+uuid4().hex+"/voice/transcribe"
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="https://testserver") as client:
            first=asyncio.create_task(client.post(path))
            await asyncio.wait_for(entered.wait(),2)
            try:
                denied=await asyncio.wait_for(client.post(path),2)
                self.assertEqual(denied.status_code,429)
                self.assertEqual(denied.headers["retry-after"],"3")
                self.assertEqual(len(calls),1)
            finally:resume.set()
            self.assertEqual((await first).status_code,200)
            self.assertEqual((await client.post(path)).status_code,200)

    async def test_poll_limits_use_fixed_route_bucket_not_identifier(self):
        from app.core.operational_safety import OperationalSafetyMiddleware
        app=FastAPI()
        @app.get("/api/v1/guest-interviews/{identifier}")
        async def poll(identifier:str):return {"ok":True}
        @app.get("/api/v1/voice/capabilities")
        async def voice():return {"ok":True}
        @app.get("/api/v1/health")
        async def health():return {"ok":True}
        app.add_middleware(OperationalSafetyMiddleware,poll_limit=2,global_poll_limit=100)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="https://testserver") as client:
            for _ in range(2):
                self.assertEqual((await client.get("/api/v1/guest-interviews/"+uuid4().hex)).status_code,200)
            denied=await client.get("/api/v1/voice/capabilities",headers={"X-Forwarded-For":"192.0.2.1"})
            self.assertEqual(denied.status_code,429)
            self.assertEqual(denied.headers["retry-after"],"60")
            self.assertEqual((await client.get("/api/v1/health")).status_code,200)

    async def test_monitor_counts_and_bounds_repeated_warning_logs(self):
        from app.core.operational_safety import SafeEvents
        now=[0.]
        monitor=SafeEvents(clock=lambda:now[0])
        with self.assertLogs("app.core.operational_safety",level="WARNING") as records:
            for _ in range(20):
                monitor.record("voice","quota_denied")
            now[0]=61
            monitor.record("voice","quota_denied")
        self.assertEqual(len(records.output),2)
        self.assertIn("suppressed=19",records.output[-1])
        self.assertFalse(monitor.record("synthetic private value","unknown"))
