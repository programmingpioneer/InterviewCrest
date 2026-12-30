"""Bounded, consent-safe next-question audio warmup."""
import asyncio
import unittest
import httpx
from app.integrations.groq_voice import VoiceUnavailable
from tests import test_phase1_contract as base
from tests import test_phase2_voice_routes as voice_tests
from tests import test_phase2_groq_voice as provider_tests
from tests import test_guest_security_readiness as fx


class PrefetchRoutes(unittest.TestCase):
    setUp = base.PhaseOneContract.setUp

    def open_fast(self, fast=True):
        self.provider = voice_tests.FakeVoice()
        self.fixture.app.state.cloud_voice_provider = self.provider
        self.spoken = []
        async def capture(text, voice_id, session_id, *, owner=None):
            self.spoken.append((text,voice_id,session_id,owner))
            return voice_tests.wav(), False
        self.provider.speak = capture
        payload=self.fixture.payload()
        payload.update(role=2,custom_role="Museum Curator",duration_seconds=300,fast_interview=fast)
        response=self.client.post(fx.API,json=payload,headers=fx.WRITE)
        self.assertEqual(response.status_code,201,response.text)
        self.sid=response.json()["url"].split("/")[-1]
        self.path=fx.API+"/"+self.sid
        self.client.get(self.path)
        self.client.post(self.path+"/begin",headers=fx.WRITE,json={})
        return self.path

    def consent(self, granted=True):
        return self.client.post(self.path+"/voice/consent",headers=fx.WRITE,
            json={"version":voice_tests.VERSION,"granted":granted})

    def speak(self,index):
        return self.client.post(self.path+"/voice/speak",headers=fx.WRITE,
            json={"index":index,"kind":"question","voice_id":"austin"})

    def prefetch(self,index,voice="austin",**extra):
        return self.client.post(self.path+"/voice/prefetch",headers=fx.WRITE,
            json={"index":index,"voice_id":voice,**extra})

    def answer(self,index):
        return self.client.post(self.path+"/answer",headers=fx.WRITE,
            json={"index":index,"text":"I checked conservation records and verified the result.",
                  "capture":"voice","source":"browser_stt"})

    def test_consent_owner_next_index_and_no_untrusted_text(self):
        self.open_fast()
        self.assertEqual(self.prefetch(1).status_code,403)
        self.assertEqual(self.consent().status_code,200)
        self.assertEqual(self.speak(0).status_code,200)
        self.assertIsNone(self.client.get(self.path).json()["voice_prefetch_index"])
        self.assertEqual(self.prefetch(2).status_code,409)
        self.assertEqual(self.prefetch(1,"diana").status_code,409)
        self.assertEqual(self.prefetch(1,text="arbitrary").status_code,422)
        self.assertEqual(self.fixture.outsider.post(self.path+"/voice/prefetch",
            headers=fx.WRITE,json={"index":1,"voice_id":"austin"}).status_code,404)
        dynamic=self.prefetch(1)
        self.assertEqual(dynamic.status_code,200,dynamic.text)
        self.assertFalse(dynamic.json()["prepared"])
        self.assertEqual(len(self.spoken),1)

    def test_only_stable_next_question_warms_once_and_normal_speak_recomputes(self):
        self.open_fast()
        self.assertEqual(self.consent().status_code,200)
        self.assertEqual(self.speak(0).status_code,200)
        self.assertEqual(self.answer(0).status_code,200)
        self.assertEqual(self.client.get(self.path).json()["voice_prefetch_index"],2)
        self.assertEqual(self.speak(1).status_code,200)
        warm=self.prefetch(2)
        self.assertEqual(warm.status_code,200,warm.text)
        self.assertEqual(warm.json(),{"prepared":True,"index":2})
        self.assertEqual(warm.headers["cache-control"],"no-store")
        self.assertEqual(len(self.spoken),3)
        self.assertFalse(self.prefetch(2).json()["prepared"])
        self.assertEqual(len(self.spoken),3)
        self.assertEqual(self.answer(1).status_code,200)
        self.assertEqual(self.speak(2).status_code,200)
        self.assertEqual(self.spoken[-1],self.spoken[-2])
        self.assertEqual(self.consent(False).status_code,200)
        self.assertEqual(self.prefetch(3).status_code,403)

    def test_legacy_session_never_receives_speculative_audio(self):
        self.open_fast(False)
        self.consent()
        self.speak(0)
        self.assertEqual(self.prefetch(1).status_code,409)
        self.assertEqual(len(self.spoken),1)


    def test_consent_withdrawn_during_warmup_returns_no_audio_or_new_call(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        self.open_fast()
        self.consent()
        self.speak(0)
        self.answer(0)
        self.speak(1)
        entered,release=threading.Event(),threading.Event()
        original=self.provider.speak
        async def hold(*args,**kwargs):
            entered.set()
            while not release.is_set():
                await asyncio.sleep(.01)
            return await original(*args,**kwargs)
        self.provider.speak=hold
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(self.prefetch,2)
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.consent(False).status_code,200)
            finally:
                release.set()
            result=future.result(timeout=5)
        self.assertEqual(result.status_code,403)
        self.assertNotIn("audio/wav",result.headers.get("content-type",""))
        self.assertEqual(self.prefetch(2).status_code,403)
        self.assertEqual(len(self.spoken),3)

    def test_advance_synthesis_is_disclosed_in_room_and_privacy(self):
        self.open_fast()
        self.assertIn("synthesized in advance",self.client.get("/guest/studio/"+self.sid).text)
        self.assertIn("synthesized in advance",self.client.get("/privacy").text)

class SingleFlight(unittest.IsolatedAsyncioTestCase):
    setUp=provider_tests.GroqVoiceTests.setUp
    adapter=provider_tests.GroqVoiceTests.adapter

    async def test_same_session_prefetch_and_playback_share_one_provider_call(self):
        started=asyncio.Event(); release=asyncio.Event(); calls=[]
        async def respond(request):
            calls.append(1);started.set()
            await release.wait()
            return httpx.Response(200,content=provider_tests.sample_wav())
        voice=self.adapter(respond)
        first=asyncio.create_task(voice.speak("Prepared question","austin","session",owner="fixture-owner"))
        await started.wait()
        second=asyncio.create_task(voice.speak("Prepared question","austin","session",owner="fixture-owner"))
        await asyncio.sleep(.02)
        release.set()
        result=await asyncio.gather(first,second)
        self.assertEqual(len(calls),1)
        self.assertEqual(result[0][0],result[1][0])
        self.assertEqual([result[0][1],result[1][1]],[False,True])
        self.assertEqual(await voice.speak("Prepared question","austin","session",owner="fixture-owner"),(result[0][0],True))

    async def test_cancelled_leader_releases_waiter_and_next_attempt(self):
        started=asyncio.Event(); release=asyncio.Event();calls=[]
        async def respond(request):
            calls.append(1);started.set();await release.wait()
            return httpx.Response(200,content=provider_tests.sample_wav())
        voice=self.adapter(respond)
        first=asyncio.create_task(voice.speak("Question","austin","session",owner="fixture-owner"))
        await started.wait()
        waiter=asyncio.create_task(voice.speak("Question","austin","session",owner="fixture-owner"))
        await asyncio.sleep(.02)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):await first
        release.set()
        with self.assertRaises(VoiceUnavailable):await asyncio.wait_for(waiter,1)
        result=await voice.speak("Question","austin","session",owner="fixture-owner")
        self.assertFalse(result[1])
        self.assertEqual(len(calls),2)
