import io
import os
import unittest
import wave
from unittest.mock import patch

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.models import Base, RateLimitBucket
from app.integrations.groq_voice import configure_voice, VoiceUnavailable


def sample_wav(frames=100):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        w.writeframes(b"\0\0" * frames)
    return out.getvalue()


class GroqVoiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool,
                               connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        self.addCleanup(engine.dispose)
        self.factory = sessionmaker(engine)
        self.env = {"IC_VOICE_ENABLED": "true", "IC_VOICE_API_KEY": "mock-not-real",
                    "IC_VOICE_TTS_PROVIDER": "groq", "IC_ENV": "development"}
        self.patch = patch.dict(os.environ, self.env, clear=True)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def adapter(self, responder):
        adapter = configure_voice(self.factory, b"x"*32)
        adapter._transport = httpx.MockTransport(responder)
        return adapter

    def test_default_and_hosted_approval(self):
        self.assertIsNone(configure_voice(self.factory, b"x"*32, hosted=True))
        with patch.dict(os.environ, {"IC_VOICE_ENABLED": "false"}):
            self.assertIsNone(configure_voice(self.factory, b"x"*32))

    async def test_multipart_and_readiness_without_reservation(self):
        def respond(request):
            self.assertTrue(request.url.path.endswith("/audio/transcriptions"))
            body = request.read()
            for part in (b"whisper-large-v3-turbo", b'name="file"', b"verbose_json"):
                self.assertIn(part, body)
            return httpx.Response(200, json={"text":"Hello world", "language":"en","duration":1.0})
        adapter = self.adapter(respond)
        self.assertTrue(adapter.capabilities()["stt_ready"])
        with self.factory() as db:
            self.assertEqual(db.query(RateLimitBucket).count(), 0)
        result = await adapter.transcribe(sample_wav(), "audio/wav", "owner", 1, 5)
        self.assertEqual(result["text"], "Hello world")
        self.assertEqual(result["duration_ms"], 1000)

    async def test_retry_and_circuit(self):
        codes = iter([500, 200, 429])
        calls = []
        def respond(request):
            calls.append(request.url.path)
            return httpx.Response(next(codes), json={"text":"OK"})
        adapter = self.adapter(respond)
        await adapter.transcribe(sample_wav(), "audio/wav", "owner", 1, 5)
        self.assertEqual(len(calls), 2)
        for _ in range(2):
            with self.assertRaises(VoiceUnavailable):
                await adapter.transcribe(sample_wav(), "audio/wav", "owner", 1, 5)
        self.assertEqual(len(calls), 3)

    async def test_tts_chunk_concat_cache(self):
        import json
        calls = []
        def respond(request):
            payload = json.loads(request.read())
            self.assertLessEqual(len(payload["input"]), 200)
            calls.append(payload)
            return httpx.Response(200, content=sample_wav())
        adapter = self.adapter(respond)
        text = "Natural interview question. " * 20
        wav, hit = await adapter.speak(text, "daniel", "session",owner="fixture-owner")
        self.assertFalse(hit)
        self.assertGreater(len(calls), 1)
        with wave.open(io.BytesIO(wav)) as w:
            self.assertEqual(w.getnframes(), len(calls)*100)
        before = len(calls)
        self.assertEqual(await adapter.speak(text, "daniel", "session",owner="fixture-owner"), (wav,True))
        self.assertEqual(len(calls),before)

    async def test_bad_response_and_quota(self):
        with patch.dict(os.environ, {"IC_VOICE_STT_GLOBAL_DAILY_REQUESTS":"1"}):
            adapter = self.adapter(lambda _:httpx.Response(200,json={"text":""}))
            with self.assertRaises(VoiceUnavailable):
                await adapter.transcribe(sample_wav(), "audio/wav", "owner", 1, 5)
            self.assertFalse(adapter.capabilities()["stt_ready"])
            with self.assertRaises(VoiceUnavailable):
                await adapter.transcribe(sample_wav(), "audio/wav", "owner", 1, 5)

    async def test_durable_quota_across_adapter_instances(self):
        with patch.dict(os.environ, {"IC_VOICE_STT_GLOBAL_DAILY_REQUESTS":"1"}):
            first = self.adapter(lambda _:httpx.Response(200,json={"text":"OK"}))
            second = self.adapter(lambda _:self.fail("Quota should block provider"))
            await first.transcribe(sample_wav(),"audio/wav","owner",1,5)
            with self.assertRaises(VoiceUnavailable):
                await second.transcribe(sample_wav(),"audio/wav","another",1,5)

    async def test_wav_format_validation_and_mime_rejection(self):
        adapter = self.adapter(lambda _:httpx.Response(200,content=b"not a wav"))
        with self.assertRaises(VoiceUnavailable):
            await adapter.speak("Hello","daniel","session",owner="fixture-owner")
        with self.assertRaises(VoiceUnavailable):
            await adapter.transcribe(b"invalid","image/jpeg","owner",1,5)

    async def test_cache_duplicate_key_accounting(self):
        import asyncio
        entered=0
        both_ready=asyncio.Event()
        async def responder(_):
            nonlocal entered
            entered+=1
            if entered==2:
                both_ready.set()
            await both_ready.wait()
            return httpx.Response(200,content=sample_wav())
        adapter=self.adapter(responder)
        # Isolate this cache-accounting test from the shared DB concurrency policy.
        adapter._tts.reserve_many=lambda _:True
        await asyncio.gather(adapter.speak("Hello","daniel","a",owner="fixture-owner"),
                             adapter.speak("Hello","daniel","b",owner="fixture-owner"))
        self.assertEqual(adapter._cache_bytes,sum(len(v[1]) for v in adapter._cache.values()))

    async def test_reserve_trusted_turn_budget(self):
        with patch.dict(os.environ, {"IC_VOICE_STT_GLOBAL_DAILY_SECONDS":"10"}):
            adapter=self.adapter(lambda _:httpx.Response(200,json={"text":"OK","duration":1}))
            result=await adapter.transcribe(sample_wav(),"audio/wav","owner",1,5,reserved_seconds=10)
            self.assertEqual(result["duration_ms"],1000)
            self.assertFalse(adapter.capabilities()["stt_ready"])
            with self.assertRaises(VoiceUnavailable):
                await adapter.transcribe(sample_wav(),"audio/wav","owner",1,5,reserved_seconds=1)

    async def test_first_tts_provider_error_is_not_masked_by_empty_wav_writer(self):
        adapter = self.adapter(lambda _:httpx.Response(429, json={"error":"private fixture content"}))
        with self.assertRaises(VoiceUnavailable) as err:
            await adapter.speak("Hello there", "daniel", "session",owner="fixture-owner")
        self.assertEqual(err.exception.reason, "voice_provider_cooldown")
        self.assertEqual(err.exception.status, 429)

    async def test_tts_rejection_logs_fixed_audio_categories_only(self):
        fixtures = {"wav_header_or_read": b"private fixture audio content",
                    "unsupported_wav_format": None, "empty_wav_frames": sample_wav(0)}
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setparams((1, 4, 24000, 0, "NONE", "not compressed"))
            w.writeframes(b"\0" * 400)
        fixtures["unsupported_wav_format"] = out.getvalue()
        for code, audio in fixtures.items():
            with self.subTest(code=code):
                adapter = self.adapter(lambda _:httpx.Response(200, content=audio))
                with self.assertLogs("app.integrations.groq_voice", level="WARNING") as captured:
                    with self.assertRaises(VoiceUnavailable) as err:
                        await adapter.speak("Hello there", "daniel", "session",owner="fixture-owner")
                self.assertEqual(err.exception.reason, "voice_audio_invalid")
                self.assertIn("Hosted TTS rejected code=" + code, " ".join(captured.output))
                self.assertNotIn("private fixture audio content", " ".join(captured.output))

    async def test_tts_owner_budget_across_distinct_sessions_and_adapters(self):
        with patch.dict(os.environ,{"IC_VOICE_TTS_OWNER_DAILY_REQUESTS":"1"}):
            first=self.adapter(lambda _:httpx.Response(200,content=sample_wav()))
            second=self.adapter(lambda _:httpx.Response(200,content=sample_wav()))
            await first.speak("First question","daniel","session-a",owner="user:1")
            audio,hit=await first.speak("First question","daniel","session-a",owner="user:1")
            self.assertTrue(hit)
            with self.assertRaises(VoiceUnavailable) as denied:
                await second.speak("New question","daniel","session-b",owner="user:1")
            self.assertEqual(denied.exception.reason,"voice_quota_unavailable")
            await second.speak("New question","daniel","session-c",owner="user:2")

    def test_invalid_owner_tts_limit_disables_adapter(self):
        with patch.dict(os.environ,{"IC_VOICE_TTS_OWNER_DAILY_REQUESTS":"21"}):
            self.assertIsNone(configure_voice(self.factory,b"x"*32))

    async def test_missing_tts_owner_denies_before_provider(self):
        adapter=self.adapter(lambda _:self.fail("Provider must not receive ownerless requests"))
        with self.assertRaises(VoiceUnavailable):
            await adapter.speak("Question","daniel","session")
