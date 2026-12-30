"""Optional, quota-bounded hosted speech. No audio or provider diagnostics are logged."""
import asyncio
from collections import OrderedDict
import hashlib
import hmac
import io
import json
import logging
import math
import os
import time
import wave

import httpx
from app.core.shared_rate_limit import SharedRateLimiter
from app.db.models import RateLimitBucket

_LOG=logging.getLogger(__name__)

ORIGIN = "https://api.groq.com/openai/v1/audio"
MAX_BYTES = 4 * 1024 * 1024
MAX_SECONDS = 120
VOICES = tuple({"id": name, "label": name.title(), "gender": gender,
                "avatar_id": "maya" if gender == "female" else "alex"}
               for gender, names in (("female", ("autumn", "diana", "hannah")),
                                     ("male", ("austin", "daniel", "troy")))
               for name in names)
MIMES = {"audio/wav":"wav", "audio/x-wav":"wav", "audio/webm":"webm",
         "audio/mp4":"mp4", "audio/ogg":"ogg", "audio/flac":"flac",
         "video/webm":"webm", "audio/mpeg":"mp3"}


class VoiceUnavailable(Exception):
    def __init__(self, reason, status=503):
        super().__init__(reason)
        self.reason, self.status = reason, status


def _positive(name, default, maximum):
    try:
        value = int(os.getenv(name, str(default)))
        if 1 <= value <= maximum:
            return value
    except ValueError:
        pass
    raise ValueError("Invalid voice limit")


def _enabled(name):
    return os.getenv(name, "").strip().lower() == "true"


def configure_voice(factory, secret, hosted=False):
    """Return None on explicit disable, missing config or invalid quota config."""
    if not _enabled("IC_VOICE_ENABLED"):
        return None
    if (hosted or os.getenv("IC_ENV", "") != "development") and not _enabled("IC_VOICE_REAL_USERS_APPROVED"):
        return None
    if os.getenv("IC_VOICE_STT_PROVIDER","groq") != "groq":
        return None
    key = os.getenv("IC_VOICE_API_KEY", "").strip()
    if (not key and _enabled("IC_VOICE_USE_LLM_KEY") and
            os.getenv("IC_LLM_PROVIDER") == "groq"):
        key = os.getenv("IC_LLM_API_KEY","").strip()
    if not key:
        return None
    try:
        return GroqVoice(factory, secret, key)
    except (TypeError, ValueError):
        from app.core.operational_safety import events
        events.record("voice","quota_config_invalid")
        return None


class GroqVoice:
    def __init__(self, factory, secret, key):
        self._factory, self._secret, self._key = factory, secret, key
        self._transport = None
        self._stt = SharedRateLimiter(factory,secret,"guest-cloud-stt-v1")
        self._tts = SharedRateLimiter(factory,secret,"guest-cloud-tts-v1")
        self.stt_model = os.getenv("IC_VOICE_STT_MODEL","whisper-large-v3-turbo")
        self.tts_model = os.getenv("IC_VOICE_TTS_MODEL","canopylabs/orpheus-v1-english")
        self.tts_provider = os.getenv("IC_VOICE_TTS_PROVIDER","browser")
        if self.tts_provider not in ("groq","browser"):
            raise ValueError("Invalid TTS provider")
        self.stt_daily = _positive("IC_VOICE_STT_GLOBAL_DAILY_REQUESTS",80,80)
        self.stt_seconds = _positive("IC_VOICE_STT_GLOBAL_DAILY_SECONDS",6000,6000)
        self.stt_rpm = _positive("IC_VOICE_STT_RPM",8,8)
        self.owner_seconds = _positive("IC_VOICE_STT_OWNER_DAILY_SECONDS",2700,2700)
        self.tts_daily = _positive("IC_VOICE_TTS_GLOBAL_DAILY_REQUESTS",80,80)
        self.tts_session = _positive("IC_VOICE_TTS_SESSION_REQUESTS",20,20)
        self.tts_owner_daily = _positive("IC_VOICE_TTS_OWNER_DAILY_REQUESTS",20,20)
        self.tts_rpm = _positive("IC_VOICE_TTS_RPM",8,8)
        self.chunk_chars = _positive("IC_VOICE_TTS_MAX_CHARS",200,200)
        self._circuit = {"stt":0.0,"tts":0.0}
        self._cache = OrderedDict()
        self._cache_bytes = 0
        self._inflight = {}

    def _remaining(self, namespace, key, limit, seconds):
        # Identical stable bucket identity as SharedRateLimiter; read only.
        now = int(time.time())
        raw = json.dumps([namespace,key,seconds,now//seconds*seconds],
                         separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
        bucket_id = hmac.new(self._secret,b"interviewcrest:quota:v1:"+raw,hashlib.sha256).hexdigest()
        with self._factory() as db:
            row = db.get(RateLimitBucket,bucket_id)
            return max(0,limit-(row.count if row else 0))

    def capabilities(self):
        stt_ns, tts_ns = "guest-cloud-stt-v1","guest-cloud-tts-v1"
        reason = None
        try:
            stt_ready = (time.monotonic() >= self._circuit["stt"] and
                         self._remaining(stt_ns,"daily",self.stt_daily,86400)>0 and
                         self._remaining(stt_ns,"seconds",self.stt_seconds,86400)>0 and
                         self._remaining(stt_ns,"rpm",self.stt_rpm,60)>0)
            remaining = self._remaining(tts_ns,"daily",self.tts_daily,86400)
            tts_ready = (self.tts_provider=="groq" and remaining>0 and
                         time.monotonic()>=self._circuit["tts"] and
                         self._remaining(tts_ns,"rpm",self.tts_rpm,60)>0)
            if not stt_ready:
                reason = "hosted_stt_quota_or_circuit"
        except Exception:
            stt_ready = tts_ready = False
            remaining, reason = 0,"voice_quota_unavailable"
        return {"enabled":True,"stt_ready":stt_ready,"tts_ready":tts_ready,
                "stt_provider":"groq","tts_provider":self.tts_provider,
                "voices":[dict(v) for v in VOICES] if self.tts_provider=="groq" else [],
                "consent_required":True,"consent_version":"2026-12-28",
                "limits":{"max_turn_seconds_coarse":MAX_SECONDS,"max_bytes":MAX_BYTES,
                          "remaining_tts_requests_coarse":remaining},
                "fallback_reason":reason,"beta_note":True}

    async def _request(self, kind, policies, endpoint, timeout, max_response, **kwargs):
        limiter = self._stt if kind == "stt" else self._tts
        try:
            async with asyncio.timeout(min(30.,float(timeout))):
                for attempt in range(2):
                    if time.monotonic() < self._circuit[kind]:
                        raise VoiceUnavailable("voice_provider_cooldown",429)
                    if not await asyncio.to_thread(limiter.reserve_many, policies):
                        raise VoiceUnavailable("voice_quota_unavailable",429)
                    async with httpx.AsyncClient(transport=self._transport, timeout=min(30.,float(timeout)),
                                                 follow_redirects=False, trust_env=False) as client:
                        async with client.stream("POST",ORIGIN+endpoint,
                                                 headers={"Authorization":"Bearer "+self._key},**kwargs) as response:
                            status = response.status_code
                            if status==429:
                                self._circuit[kind]=time.monotonic()+60
                                raise VoiceUnavailable("voice_provider_cooldown",429)
                            if 500<=status<600 and attempt==0:
                                continue
                            if status!=200:
                                raise VoiceUnavailable("voice_provider_unavailable")
                            body=bytearray()
                            async for chunk in response.aiter_bytes():
                                if len(body)+len(chunk)>max_response:
                                    raise VoiceUnavailable("voice_response_too_large")
                                body.extend(chunk)
                            return bytes(body)
        except (TimeoutError,httpx.HTTPError):
            raise VoiceUnavailable("voice_request_timeout") from None
        except VoiceUnavailable:
            raise
        except Exception:
            raise VoiceUnavailable("voice_quota_unavailable") from None
        raise VoiceUnavailable("voice_provider_unavailable")

    async def transcribe(self,data,mime,owner,seconds,timeout=15,*,reserved_seconds=None):
        mime=mime.split(";",1)[0].strip().lower() if isinstance(mime,str) else ""
        if (not isinstance(data,bytes) or not 0<len(data)<=MAX_BYTES or mime not in MIMES
                or not isinstance(seconds,(int,float)) or not math.isfinite(seconds)
                or not 0<seconds<=MAX_SECONDS or not isinstance(owner,str) or not 1<=len(owner)<=256):
            raise VoiceUnavailable("invalid_audio",400)
        reserve=seconds if reserved_seconds is None else reserved_seconds
        if not isinstance(reserve,(int,float)) or not math.isfinite(reserve) or not seconds<=reserve<=MAX_SECONDS:
            raise VoiceUnavailable('invalid_audio_duration',400)
        weight=math.ceil(reserve)
        policies=[("daily",self.stt_daily,86400,1),("seconds",self.stt_seconds,86400,weight),
                  ("rpm",self.stt_rpm,60,1),("owner:"+owner,self.owner_seconds,86400,weight)]
        response = await self._request("stt",policies,"/transcriptions",timeout,64*1024,
            files={"file":("recording."+MIMES[mime],data,mime)},
            data={"model":self.stt_model,"language":"en","response_format":"verbose_json","temperature":"0"})
        try:
            payload=json.loads(response)
            text=payload["text"].strip()
            lang=payload.get("language","en")
            duration=payload.get("duration",seconds)
            if (not isinstance(text,str) or not 1<=len(text)<=4000 or
                    not isinstance(lang,str) or len(lang)>32 or
                    not isinstance(duration,(int,float)) or not math.isfinite(duration) or
                    not 0<=duration<=seconds+5):
                raise ValueError
            return {"text":text,"language":lang,"duration_ms":round(duration*1000)}
        except (ValueError,TypeError,AttributeError,KeyError):
            raise VoiceUnavailable("voice_transcript_invalid",422) from None

    def _chunks(self,text):
        remaining=text.strip()
        while len(remaining)>self.chunk_chars:
            boundary=remaining.rfind(" ",0,self.chunk_chars+1)
            if boundary<=0:
                boundary=self.chunk_chars
            yield remaining[:boundary].strip()
            remaining=remaining[boundary:].lstrip()
        if remaining:
            yield remaining

    async def speak(self,text,voice_id,session_id,*,owner=None):
        if self.tts_provider!="groq":
            raise VoiceUnavailable("hosted_tts_disabled")
        if (voice_id not in {v["id"] for v in VOICES} or not isinstance(text,str)
                or not 1<=len(text.strip())<=4000 or not isinstance(session_id,str)
                or not 1<=len(session_id)<=256 or not isinstance(owner,str) or not 1<=len(owner)<=256):
            raise VoiceUnavailable("invalid_voice_request",400)
        key=hashlib.sha256(json.dumps([self.tts_model,voice_id,text]).encode()).digest()
        cached=self._cache.get(key)
        if cached:
            if cached[0]>time.monotonic():
                self._cache.move_to_end(key)
                return cached[1],True
            self._cache_bytes-=len(self._cache.pop(key)[1])
        # One in-flight generation per authorized session, voice and exact text.
        # A warmup and live playback share the same durable quota reservation.
        flight_key=(session_id,owner,key)
        pending=self._inflight.get(flight_key)
        if pending is not None:
            wav,_=await asyncio.shield(pending)
            return wav,True
        if len(self._inflight)>=32:
            raise VoiceUnavailable("voice_quota_unavailable",429)
        pending=asyncio.get_running_loop().create_future()
        self._inflight[flight_key]=pending
        try:
            result=await self._synthesize(text,voice_id,session_id,owner,key)
            pending.set_result(result)
            return result
        except asyncio.CancelledError:
            pending.set_exception(VoiceUnavailable("voice_request_timeout"))
            pending.exception()
            raise
        except Exception as exc:
            pending.set_exception(exc)
            pending.exception()
            raise
        finally:
            self._inflight.pop(flight_key,None)

    async def _synthesize(self,text,voice_id,session_id,owner,key):
        policies=[("daily",self.tts_daily,86400,1),("rpm",self.tts_rpm,60,1),
                  ("session:"+session_id,self.tts_session,86400,1),
                  ("owner:"+owner,self.tts_owner_daily,86400,1)]
        def reject_audio(code):
            # Fixed categories only: no audio, user text or response snippets.
            _LOG.warning("Hosted TTS rejected code=%s", code)
            return VoiceUnavailable("voice_audio_invalid")
        fmt=None
        parts=[]
        frame_bytes=0
        for chunk in self._chunks(text):
            # Do not open a writer before the first verified response: its close()
            # raises on missing parameters and masks quota/circuit/transport errors.
            body=await self._request("tts",policies,"/speech",30,MAX_BYTES,
                 json={"model":self.tts_model,"input":chunk,"voice":voice_id,"response_format":"wav"})
            try:
                with wave.open(io.BytesIO(body),"rb") as reader:
                    current=(reader.getnchannels(),reader.getsampwidth(),reader.getframerate(),reader.getcomptype())
                    if current[0] not in (1,2) or current[1] != 2 or not 8000<=current[2]<=48000 or current[3]!="NONE":
                        raise reject_audio("unsupported_wav_format")
                    if fmt is None:
                        fmt=current
                    if current!=fmt:
                        raise reject_audio("wav_format_changed")
                    frames=reader.readframes(reader.getnframes())
                    if not frames:
                        raise reject_audio("empty_wav_frames")
                    if len(frames) % (current[0]*current[1]):
                        raise reject_audio("unaligned_wav_frames")
                    if frame_bytes+len(frames)+44>MAX_BYTES:
                        raise reject_audio("wav_output_too_large")
                    frame_bytes+=len(frames)
                    parts.append(frames)
            except (ValueError,wave.Error,EOFError):
                raise reject_audio("wav_header_or_read") from None
        if fmt is None:
            raise reject_audio("empty_wav_frames")
        out=io.BytesIO()
        try:
            with wave.open(out,"wb") as writer:
                writer.setparams((fmt[0],fmt[1],fmt[2],0,"NONE","not compressed"))
                for frames in parts:
                    writer.writeframesraw(frames)
            wav=out.getvalue()
        except (ValueError,wave.Error,EOFError):
            raise reject_audio("wav_output_write") from None
        old=self._cache.pop(key,None)
        if old is not None:
            self._cache_bytes-=len(old[1])
        self._cache[key]=(time.monotonic()+300,wav)
        self._cache_bytes+=len(wav)
        while len(self._cache)>32 or self._cache_bytes>8*1024*1024:
            self._cache_bytes-=len(self._cache.popitem(last=False)[1][1])
        return wav,False
