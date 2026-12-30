"""Phase 2 voice route tests: synthetic PCM, mocked provider, disposable DB."""
import asyncio
import io
import unittest
import threading
from concurrent.futures import ThreadPoolExecutor
import wave
from datetime import timedelta
from uuid import uuid4
from app.db.models import GuestInterview, utcnow
from app.modules.interviews import guest
from tests import test_phase1_contract as base
from tests import test_guest_security_readiness as fx

VERSION="2026-12-28"

def wav(seconds=1):
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes(b"\x01\x00"*int(16000*seconds))
    return out.getvalue()

class FakeVoice:
    def __init__(self):self.stt_calls=0;self.tts_calls=0
    def capabilities(self):
        return {"enabled":True,"stt_ready":True,"tts_ready":True,"stt_provider":"groq","tts_provider":"groq",
            "voices":[{"id":"austin","label":"Austin","gender":"male","avatar_id":"alex"}],
            "consent_required":True,"consent_version":VERSION,"limits":{},"fallback_reason":None,"beta_note":True}
    async def transcribe(self,data,mime,owner,seconds,timeout=15,reserved_seconds=None):
        self.stt_calls+=1
        return {"text":"I verified the artifact condition.","language":"en","duration_ms":round(seconds*1000)}
    async def speak(self,text,voice_id,session_id,*,owner=None):
        self.tts_calls+=1;return wav(),False

class VoiceRouteTests(unittest.TestCase):
    setUp=base.PhaseOneContract.setUp
    open=base.PhaseOneContract.open
    def start(self):
        self.provider=FakeVoice()
        self.fixture.app.state.cloud_voice_provider=self.provider
        sid=self.open(True);p=fx.API+"/"+sid
        self.client.post(p+"/begin",json={},headers=fx.WRITE)
        self.client.post(p+"/turn-start",json={"index":0},headers=fx.WRITE)
        r=self.client.post(p+"/voice/consent",json={"version":VERSION,"granted":True},headers=fx.WRITE)
        self.assertEqual(r.status_code,200,r.text)
        return sid,p
    def data(self,sid):
        with self.factory() as db:return guest.state_of(db.get(GuestInterview,sid))
    def stop(self,p,key,index=0):
        return self.client.post(p+"/voice/recording-stop",json={"index":index,"duration_ms":1000,"idempotency_key":key},headers=fx.WRITE)
    def transcribe(self,p,key,blob=None,duration=1000,index=0):
        return self.client.post(p+"/voice/transcribe",files={"file":("test.wav",wav() if blob is None else blob,"audio/wav")},
            data={"index":str(index),"duration_ms":str(duration),"idempotency_key":key},headers=fx.WRITE)
    def test_defaults_disabled(self):
        r=self.client.get("/api/v1/voice/capabilities")
        self.assertEqual(r.status_code,200)
        self.assertFalse(r.json()["enabled"])
        self.assertFalse(r.json()["stt_ready"])
    def test_stop_timer_idempotent_and_transcription_answer(self):
        sid,p=self.start();key=uuid4().hex
        first=self.stop(p,key);self.assertEqual(first.status_code,200,first.text)
        retry=self.stop(p,key)
        self.assertEqual(first.json()["stopped_at"],retry.json()["stopped_at"])
        self.assertEqual(self.stop(p,uuid4().hex).status_code,409)
        t=self.transcribe(p,key);self.assertEqual(t.status_code,200,t.text)
        self.assertFalse(self.data(sid)["answers"])
        self.assertEqual(self.transcribe(p,key).json()["pending_transcript_id"],t.json()["pending_transcript_id"])
        self.assertEqual(self.provider.stt_calls,1)
        result=self.client.post(p+"/answer",json={"index":0,"text":"client override","capture":"voice",
            "pending_transcript_id":t.json()["pending_transcript_id"]},headers=fx.WRITE)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.data(sid)["answers"][0]["text"],"I verified the artifact condition.")
        self.assertNotIn("recording_stop",self.data(sid)["voice"])
    def test_missing_stop_and_revocation_and_bad_duration(self):
        sid,p=self.start();key=uuid4().hex
        self.assertIn(self.transcribe(p,key).status_code,(409,422))
        self.assertEqual(self.provider.stt_calls,0)
        self.stop(p,key)
        self.assertEqual(self.transcribe(p,key,wav(),duration=9000).status_code,422)
        self.assertEqual(self.provider.stt_calls,0)
        self.assertEqual(self.client.post(p+"/voice/consent",json={"version":VERSION,"granted":False},headers=fx.WRITE).status_code,200)
        self.assertEqual(self.stop(p,key).status_code,403)
        self.assertEqual(self.transcribe(p,key).status_code,403)
        self.assertFalse(self.data(sid)["answers"])
    def test_expired_stop_and_unmarked_typed_submission(self):
        sid,p=self.start();key=uuid4().hex
        self.stop(p,key)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            state["voice"]["recording_stop"]["expires_at"]=(utcnow()-timedelta(seconds=1)).isoformat()
            item.state=guest.encoded(state);item.revision+=1
        self.assertEqual(self.transcribe(p,key).status_code,409)
        self.assertEqual(self.client.post(p+"/answer",json={"index":0,"text":"Not captured","capture":"voice"},headers=fx.WRITE).status_code,422)
        self.assertFalse(self.data(sid)["answers"])
    def test_server_owned_tts_and_identity(self):
        sid,p=self.start()
        self.client.get(p)
        good=self.client.post(p+"/voice/speak",json={"index":0,"kind":"question","voice_id":"austin"},headers=fx.WRITE)
        self.assertEqual(good.status_code,200,good.text[:100])
        self.assertEqual(good.headers["content-type"],"audio/wav")
        bad=self.client.post(p+"/voice/speak",json={"index":0,"kind":"question","voice_id":"austin","text":"arbitrary"},headers=fx.WRITE)
        self.assertEqual(bad.status_code,422)
        self.assertEqual(self.provider.tts_calls,1)

    def test_hosted_repeat_preserves_question_without_replaying_lead_in(self):
        sid,p=self.start()
        self.client.get(p)
        spoken=[]
        async def capture(text,voice_id,session_id,*,owner=None):
            spoken.append(text)
            return wav(),False
        self.provider.speak=capture
        question=self.data(sid)["questions"][0]["text"]
        for kind in ("opening","repeat"):
            result=self.client.post(p+"/voice/speak",json={"index":0,"kind":kind,"voice_id":"austin"},headers=fx.WRITE)
            self.assertEqual(result.status_code,200)
        self.assertTrue(spoken[0].endswith(question))
        self.assertGreater(len(spoken[0]),len(question))
        self.assertEqual(spoken[1],question)
        self.assertEqual(self.client.post(p+"/voice/speak",json={"index":1,"kind":"repeat","voice_id":"austin"},headers=fx.WRITE).status_code,409)
        self.assertEqual(len(spoken),2)

    def test_concurrent_upload_and_withdrawal_discards_inflight_result(self):
        sid,p=self.start();key=uuid4().hex;self.stop(p,key)
        entered=threading.Event();release=threading.Event()
        async def delayed(data,mime,owner,seconds,timeout=15,reserved_seconds=None):
            self.provider.stt_calls+=1
            entered.set()
            while not release.is_set():await asyncio.sleep(.015)
            return {"text":"Unwanted transcript after withdrawal","duration_ms":1000,"language":"en"}
        self.provider.transcribe=delayed
        with ThreadPoolExecutor(max_workers=1) as thread:
            future=thread.submit(self.transcribe,p,key)
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual(self.transcribe(p,key).status_code,409)
                self.assertEqual(self.client.post(p+"/voice/consent",json={"version":VERSION,"granted":False},headers=fx.WRITE).status_code,200)
            finally:release.set()
            result=future.result(10)
        self.assertEqual(result.status_code,403,result.text)
        self.assertEqual(self.provider.stt_calls,1)
        state=self.data(sid)
        self.assertFalse(state["answers"])
        self.assertNotIn("pending_transcript",state)
        self.assertFalse(state["voice"]["consent"]["granted"])

    def test_quota_failure_and_reload_keep_previous_answer(self):
        from app.integrations.groq_voice import VoiceUnavailable
        sid,p=self.start()
        original=self.client.post(p+"/answer",json={"index":0,"text":"I planned safe exhibits.","capture":"voice","source":"browser_stt"},headers=fx.WRITE)
        self.assertEqual(original.status_code,200,original.text)
        self.client.post(p+"/turn-start",json={"index":1},headers=fx.WRITE)
        key=uuid4().hex
        self.assertEqual(self.stop(p,key,index=1).status_code,200)
        async def failed(*args,**kwargs):raise VoiceUnavailable("quota",503)
        self.provider.transcribe=failed
        failed_response=self.transcribe(p,key,index=1)
        self.assertEqual(failed_response.status_code,503)
        self.assertEqual(failed_response.json()["fallback"],"browser")
        state=self.data(sid)
        self.assertEqual(len(state["answers"]),1)
        self.assertEqual(state["answers"][0]["text"],"I planned safe exhibits.")
        self.assertNotIn("pending_transcript",state)
        self.assertEqual(self.client.get(p).json()["answered"],1)
        self.assertIn("I planned safe exhibits.",self.client.get("/guest/studio/"+sid).text)

    def test_oversize_upload_and_bad_identity_rejected(self):
        sid,p=self.start();key=uuid4().hex;self.stop(p,key)
        self.assertEqual(self.transcribe(p,key,b"x"*(4*1024*1024+1)).status_code,413)
        self.assertEqual(self.provider.stt_calls,0)
        self.client.get(p)
        self.assertEqual(self.client.post(p+"/voice/speak",json={"index":0,"kind":"question","voice_id":"austin"},headers=fx.WRITE).status_code,200)
        self.assertEqual(self.client.post(p+"/voice/speak",json={"index":0,"kind":"question","voice_id":"diana"},headers=fx.WRITE).status_code,409)
        self.assertNotIn("raw_audio",self.data(sid))

    def test_fifteen_minute_plan_accepts_over_sixty_seconds(self):
        self.provider=FakeVoice();self.fixture.app.state.cloud_voice_provider=self.provider
        data=self.fixture.payload();data.update(role=2,custom_role="Museum Curator",duration_seconds=900)
        result=self.client.post(fx.API,json=data,headers=fx.WRITE)
        sid=result.json()["url"].rsplit("/",1)[-1];p=fx.API+"/"+sid
        self.client.post(p+"/begin",json={},headers=fx.WRITE)
        self.client.post(p+"/turn-start",json={"index":0},headers=fx.WRITE)
        self.client.post(p+"/voice/consent",json={"version":VERSION,"granted":True},headers=fx.WRITE)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            self.assertEqual(guest.turn_budget_seconds(state,0),65)
            self.assertEqual(sum(guest.turn_budget_seconds(state,i) for i in range(14)),900)
            now=utcnow();state["turn_started_at"]=(now-timedelta(seconds=64)).isoformat()
            state["turn_deadline"]=(now+timedelta(seconds=1)).isoformat()
            item.state=guest.encoded(state);item.revision+=1
        key=uuid4().hex
        r=self.client.post(p+"/voice/recording-stop",json={"index":0,"duration_ms":64000,"idempotency_key":key},headers=fx.WRITE)
        self.assertEqual(r.status_code,200,r.text)
        r=self.transcribe(p,key,wav(64),duration=64000)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["duration_ms"],64000)
        self.assertFalse(self.data(sid)["answers"])

    def test_large_multipart_does_not_bypass_security_or_write_on_overflow(self):
        sid,p=self.start();key=uuid4().hex
        payload={"index":"0","duration_ms":"1500","idempotency_key":key}
        blob=wav(1.5)
        self.fixture.outsider.get("/guest/setup")
        outsider=self.fixture.outsider.post(p+"/voice/transcribe",files={"file":("x.wav",blob,"audio/wav")},data=payload,headers=fx.WRITE)
        self.assertEqual(outsider.status_code,404)
        self.assertEqual(self.transcribe(p,key,blob,duration=1500).status_code,409)
        self.stop(p,key)
        self.assertEqual(self.transcribe(p,key,blob,duration=9000).status_code,422)
        before=self.data(sid)
        def chunks():
            for _ in range(5):yield b"x"*(1024*1024)
        res=self.client.post(p+"/voice/transcribe",content=chunks(),headers={**fx.WRITE,"Content-Type":"multipart/form-data; boundary=x","Content-Length":"10"})
        self.assertEqual(res.status_code,413,res.text)
        self.assertEqual(self.data(sid),before)
        self.assertEqual(self.provider.stt_calls,0)
        self.client.post(p+"/voice/consent",json={"version":VERSION,"granted":False},headers=fx.WRITE)
        self.assertEqual(self.transcribe(p,key,blob,duration=1500).status_code,403)
        self.assertEqual(self.provider.stt_calls,0)

    def test_transcription_failure_can_retry_same_recording_without_duplicate_answer(self):
        from app.integrations.groq_voice import VoiceUnavailable
        sid,p=self.start();key=uuid4().hex;self.stop(p,key)
        original=self.provider.transcribe
        async def failed(*a,**kw):raise VoiceUnavailable("quota",503)
        self.provider.transcribe=failed
        self.assertEqual(self.transcribe(p,key,wav(1.2),duration=1200).status_code,503)
        self.assertNotIn("transcript_job",self.data(sid)["voice"])
        self.assertFalse(self.data(sid)["answers"])
        self.provider.transcribe=original
        t=self.transcribe(p,key,wav(1.2),duration=1200)
        self.assertEqual(t.status_code,200,t.text)
        ans=self.client.post(p+"/answer",json={"index":0,"text":"Ignored client","capture":"voice","source":"hosted_stt","pending_transcript_id":t.json()["pending_transcript_id"]},headers=fx.WRITE)
        self.assertEqual(ans.status_code,200,ans.text)
        self.assertEqual(len(self.data(sid)["answers"]),1)
        self.assertEqual(self.provider.stt_calls,1)

    def test_multipart_overhead_independently_bounded(self):
        sid,p=self.start();key=uuid4().hex;self.stop(p,key)
        # Valid framing with a large preamble, despite a small audio file.
        body=b"x"*65537+b"\r\n--boundary\r\nContent-Disposition: form-data; name=\"file\"; filename=\"x.wav\"\r\nContent-Type: audio/wav\r\n\r\n"+wav()
        for name,value in (("index","0"),("duration_ms","1000"),("idempotency_key",key)):
            body+=b"\r\n--boundary\r\nContent-Disposition: form-data; name=\""+name.encode()+b"\"\r\n\r\n"+value.encode()
        body+=b"\r\n--boundary--\r\n"
        result=self.client.post(p+"/voice/transcribe",content=body,headers={**fx.WRITE,"Content-Type":"multipart/form-data; boundary=boundary"})
        self.assertEqual(result.status_code,413,result.text)
        self.assertEqual(self.provider.stt_calls,0)

    def test_provider_failure_reason_is_allowlisted_not_raw(self):
        sid,p=self.start()
        self.client.get(p)
        key=uuid4().hex
        self.assertEqual(self.stop(p,key).status_code,200)
        marker="synthetic private adapter diagnostic"
        class BadAdapterError(Exception):
            reason=marker
        async def bad(*args,**kwargs):raise BadAdapterError(marker)
        self.provider.speak=bad;self.provider.transcribe=bad
        for r in (
            self.client.post(p+"/voice/speak",json={"index":0,"kind":"question","voice_id":"austin"},headers=fx.WRITE),
            self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE),
            self.transcribe(p,key),
        ):
            self.assertEqual(r.status_code,503)
            self.assertEqual(r.json()["reason"],"unavailable")
            self.assertNotIn(marker,r.text)
        self.assertNotIn("transcript_job",self.data(sid)["voice"])

    def test_tts_passes_server_owned_identity_to_provider(self):
        sid,p=self.start()
        self.client.get(p)
        seen=[]
        async def capture(text,voice_id,session_id,*,owner=None):
            seen.append(owner)
            return wav(),False
        self.provider.speak=capture
        self.assertEqual(self.client.post(p+"/voice/speak",json={"index":0,"kind":"question","voice_id":"austin"},headers=fx.WRITE).status_code,200)
        self.assertEqual(self.client.post("/api/v1/voice/preview",json={"voice_id":"austin"},headers=fx.WRITE).status_code,200)
        self.assertEqual(len(seen),2)
        self.assertTrue(seen[0].startswith("guest:") or seen[0].startswith("user:"))
        self.assertEqual(seen[0],seen[1])
