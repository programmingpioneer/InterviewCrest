"""Opt-in guest cloud speech. No raw audio persistence, provider off by default."""
import asyncio
import math
import os
import re
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from app.db.models import GuestInterview, utcnow
from . import guest
from .transcription_timing import transcription_grace
from app.core.beta_access import BetaAccessRequired, gate_for, require_voice

router=APIRouter(prefix="/api/v1")
from app.core.http_security import VOICE_AUDIO_MAX, VOICE_MULTIPART_OVERHEAD_MAX, log_voice_body_limit
MAX_AUDIO=VOICE_AUDIO_MAX
MIMES={"audio/wav","audio/wave","audio/x-wav","audio/webm","audio/mp4","audio/x-m4a",
       "audio/ogg","audio/flac","audio/x-flac"}
VOICE_IDS={"autumn","diana","hannah","austin","daniel","troy"}
CONSENT_VERSION="2026-12-28"


def version():return os.getenv("IC_VOICE_CONSENT_VERSION",CONSENT_VERSION)

def provider(request):
    require_voice(request)
    obj=getattr(request.app.state,"cloud_voice_provider",None)
    if obj is None:raise HTTPException(503,"Hosted voice is unavailable. Use browser voice if supported.")
    return obj


def consented(state):
    consent=state.get("voice",{}).get("consent",{})
    if consent.get("granted") is not True or consent.get("version")!=version():
        raise HTTPException(403,"Voice consent is required or withdrawn. Accept consent before using hosted voice.")
    return consent


def check_turn(state,index):
    if (state.get("plan_status","ready")!="ready" or state.get("finished") or not state.get("started_at")
            or index!=len(state["answers"]) or index>=len(state["questions"])):
        raise HTTPException(409,"This question is not available. Reload the saved interview.")


def owner_key(db,request,item):
    user=guest.user_for(db,request)
    return "user:"+str(user.id) if user else "guest:"+item.owner_digest


_VOICE_FAILURES={"unavailable","timeout","voice_quota_unavailable","voice_provider_cooldown",
    "voice_provider_unavailable","voice_response_too_large","voice_request_timeout",
    "voice_transcript_invalid","voice_audio_invalid","hosted_tts_disabled","invalid_audio",
    "invalid_audio_duration","invalid_voice_request"}

def safe_voice_failure(exc):
    from app.integrations.groq_voice import VoiceUnavailable
    if isinstance(exc,VoiceUnavailable) and type(exc.reason) is str and exc.reason in _VOICE_FAILURES:
        return exc.reason
    return "timeout" if isinstance(exc,TimeoutError) else "unavailable"

def retry(reason="unavailable",status=503):
    from app.core.operational_safety import events
    if type(reason) is not str or reason not in _VOICE_FAILURES:reason="unavailable"
    code="quota_denied" if reason=="voice_quota_unavailable" else "provider_cooldown" if reason=="voice_provider_cooldown" else "provider_unavailable"
    events.record("voice",code)
    return JSONResponse({"detail":"Hosted voice unavailable. Retry or choose browser voice if supported.",
        "fallback":"browser","reason":reason},status_code=status,headers={"Cache-Control":"no-store"})


@router.get("/voice/capabilities")
def capabilities(request:Request):
    obj=getattr(request.app.state,"cloud_voice_provider",None)
    disabled={"enabled":False,"stt_ready":False,"tts_ready":False,"stt_provider":"none",
        "tts_provider":"browser","voices":[],"consent_required":True,"consent_version":version(),
        "limits":{"max_bytes":MAX_AUDIO,"max_turn_seconds_coarse":90},"fallback_reason":"disabled","beta_note":True}
    gate=gate_for(request)
    if gate and not gate.allowed(request):return {**disabled,"fallback_reason":gate.error}
    if obj is None:return disabled
    try:
        result=obj.capabilities()
        return {**disabled,**result,"consent_version":version()}
    except Exception:
        return {**disabled,"fallback_reason":"unavailable"}


class ConsentInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    version:str=Field(min_length=1,max_length=40)
    granted:bool=Field(strict=True)


class StopInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    index:int=Field(ge=0,lt=guest.MAX_TURN_COUNT,strict=True)
    idempotency_key:str=Field(min_length=8,max_length=80,pattern=r"^[A-Za-z0-9_-]+$")
    duration_ms:int=Field(ge=0,le=120000,strict=True)


class SpeakInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    index:int=Field(ge=0,le=guest.MAX_TURN_COUNT,strict=True)
    kind:Literal["question","follow_up","closing","opening","repeat"]
    voice_id:Literal["autumn","diana","hannah","austin","daniel","troy"]


class PrefetchInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    index:int=Field(ge=1,lt=guest.MAX_TURN_COUNT,strict=True)
    voice_id:Literal["autumn","diana","hannah","austin","daniel","troy"]


class PreviewInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    voice_id:Literal["autumn","diana","hannah","austin","daniel","troy"]


@router.post("/guest-interviews/{identifier}/voice/consent")
def consent(request:Request,identifier:UUID,data:ConsentInput):
    provider(request)
    if data.version!=version():raise HTTPException(409,"Voice consent changed. Review it again.")
    now=utcnow().isoformat()
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex);state=guest.state_of(item)
        if state["finished"]:raise HTTPException(409,"Interview already completed.")
        voice=state.setdefault("voice",{})
        voice["mode"]="hosted" if data.granted else "browser"
        voice["consent"]={"granted":data.granted,"version":version(),
            "granted_at":now if data.granted else None,"withdrawn_at":None if data.granted else now}
        if not data.granted:
            for key in ("recording_stop","transcript_job"):voice.pop(key,None)
            state.pop("pending_transcript",None)
        guest.save_state(db,item,state,guest.review_deadline(state))
    return {"granted":data.granted,"version":version()}


@router.post("/guest-interviews/{identifier}/voice/recording-stop")
def recording_stop(request:Request,identifier:UUID,data:StopInput):
    provider(request)
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex);state=guest.state_of(item)
        consented(state);check_turn(state,data.index)
        voice=state["voice"];now=utcnow()
        existing=voice.get("recording_stop")
        if existing and existing.get("index")==data.index:
            if existing.get("idempotency_key")==data.idempotency_key:
                return {"index":data.index,"stopped_at":existing["stopped_at"],"expires_at":existing["expires_at"]}
            until=guest.parse_review_time(existing.get("expires_at"))
            if until and now<until:raise HTTPException(409,"A recording is already awaiting transcription. Retry that recording.")
        started=guest.parse_review_time(state.get("turn_started_at"))
        deadline=guest.parse_review_time(state.get("turn_deadline"))
        if not started or not deadline or not started<=now<=deadline+timedelta(seconds=5):
            raise HTTPException(409,"Answer recording time expired. Retry the microphone if time remains.")
        stop={"index":data.index,"idempotency_key":data.idempotency_key,
              "stopped_at":now.isoformat(),"expires_at":(now+timedelta(seconds=transcription_grace())).isoformat()}
        voice["recording_stop"]=stop;voice.pop("transcript_job",None)
        state.pop("pending_transcript",None)
        guest.save_state(db,item,state,guest.review_deadline(state))
    return {"index":data.index,"stopped_at":stop["stopped_at"],"expires_at":stop["expires_at"]}


async def read_upload(request):
    """Memory-only, bounded multipart. Never invoke framework UploadFile spooling."""
    ct=request.headers.get("content-type","")
    if not ct.lower().startswith("multipart/form-data;") or len(ct)>300 or "\r" in ct or "\n" in ct:
        raise HTTPException(422,"Send a supported recorded audio file.")
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>MAX_AUDIO+VOICE_MULTIPART_OVERHEAD_MAX:
            log_voice_body_limit([v for k,v in request.scope.get("headers",[]) if k.lower()==b"content-length"])
            raise HTTPException(413,"Audio upload is too large. Retry a shorter recording.")
        raw.extend(chunk)
    try:
        msg=BytesParser(policy=policy.default).parsebytes(b"Content-Type: "+ct.encode("ascii")+b"\r\nMIME-Version: 1.0\r\n\r\n"+raw)
        if not msg.is_multipart():raise ValueError()
        fields={}
        for part in msg.iter_parts():
            name=part.get_param("name",header="content-disposition")
            if (part.is_multipart() or name not in ("file","index","duration_ms","idempotency_key")
                    or name in fields or part.get("Content-Transfer-Encoding","").lower() not in ("","binary","8bit")):
                raise ValueError()
            content=part.get_payload(decode=True)
            if not isinstance(content,bytes):raise ValueError()
            fields[name]=(content,part.get_content_type())
        if set(fields)!={"file","index","duration_ms","idempotency_key"}:raise ValueError()
        data,mime=fields["file"]
        if len(data)>MAX_AUDIO or len(raw)-len(data)>VOICE_MULTIPART_OVERHEAD_MAX:
            log_voice_body_limit([v for k,v in request.scope.get("headers",[]) if k.lower()==b"content-length"])
            raise HTTPException(413,"Audio upload is too large.")
        index=int(fields["index"][0].decode("ascii"))
        hint=int(fields["duration_ms"][0].decode("ascii"))
        key=fields["idempotency_key"][0].decode("ascii")
        if not 0<=index<guest.MAX_TURN_COUNT or not 0<hint<=120000 or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",key):
            raise ValueError()
        if mime not in MIMES:raise ValueError()
        return data,mime,index,hint,key
    except (ValueError,TypeError,UnicodeError,KeyError):
        raise HTTPException(422,"Unsupported or incomplete audio recording. Retry the microphone.") from None


def stop_check(state,index,key,now):
    stop=state.get("voice",{}).get("recording_stop") or {}
    until=guest.parse_review_time(stop.get("expires_at"))
    stopped=guest.parse_review_time(stop.get("stopped_at"))
    if stop.get("index")!=index or stop.get("idempotency_key")!=key or not until or not stopped or now>=until:
        raise HTTPException(409,"Recording transcription window expired or missing. Retry the recording.")
    return stopped,until


def public_transcript(pending):
    return {"text":pending["text"],"duration_ms":pending["duration_ms"],"language":pending["language"],
            "request_id":pending["id"],"pending_transcript_id":pending["id"]}


def release_job(factory,identifier,token):
    for _ in range(4):
        with factory() as db:
            item=db.get(GuestInterview,identifier)
            if not item:return
            state=guest.state_of(item);voice=state.get("voice",{})
            if (voice.get("transcript_job") or {}).get("token")!=token:return
            voice.pop("transcript_job",None)
            if guest.save_review_state(db,item,state):return


@router.post("/guest-interviews/{identifier}/voice/transcribe")
async def transcribe(request:Request,identifier:UUID):
    obj=provider(request);factory=request.app.state.session_factory
    # Reject unauthorized or withdrawn requests before parsing any audio.
    with factory() as db:
        item=guest.owned(db,request,identifier.hex);consented(guest.state_of(item))
    data,mime,index,hint,key=await read_upload(request)
    from app.integrations.audio_duration import duration_seconds
    try:seconds=duration_seconds(data,mime)
    except ValueError:raise HTTPException(422,"Audio duration could not be verified. Retry the microphone.") from None
    if not math.isfinite(seconds) or seconds<.2 or abs(seconds-hint/1000)>3:
        raise HTTPException(422,"Audio duration did not match the recording. Retry the microphone.")
    token=uuid4().hex
    with factory() as db:
        item=guest.owned(db,request,identifier.hex);state=guest.state_of(item)
        consented(state);check_turn(state,index)
        now=utcnow();voice=state["voice"];pending=state.get("pending_transcript")
        if pending and pending.get("index")==index:
            expiry=guest.parse_review_time(pending.get("expires_at"))
            if expiry and expiry>now:
                if pending.get("idempotency_key")==key:return public_transcript(pending)
                raise HTTPException(409,"This answer already has a saved transcript. Retry submission.")
            state.pop("pending_transcript",None)
        stopped,until=stop_check(state,index,key,now)
        budget=min(guest.turn_budget_seconds(state,index)+5,90)
        if seconds>budget or len(data)>min(math.ceil(budget)*48*1024,MAX_AUDIO):
            raise HTTPException(422,"Recording exceeds this question's speaking allowance.")
        started=guest.parse_review_time(state.get("turn_started_at"))
        if not started or seconds>(stopped-started).total_seconds()+3:
            raise HTTPException(422,"Recording duration exceeds the server speaking window.")
        job=voice.get("transcript_job")
        if job and job.get("index")==index:
            lease=guest.parse_review_time(job.get("until"))
            if lease and lease>now:raise HTTPException(409,"Transcription is already in progress.")
        voice["transcript_job"]={"token":token,"index":index,"key":key,"until":until.isoformat()}
        owner=owner_key(db,request,item)
        guest.save_state(db,item,state,guest.review_deadline(state))
    try:
        remaining=(until-utcnow()).total_seconds()
        if remaining<=0:raise TimeoutError()
        # Reserve the full turn budget, not an attacker-controlled container duration.
        async with asyncio.timeout(remaining):
            result=await obj.transcribe(data,{"audio/wave":"audio/wav","audio/x-m4a":"audio/mp4","audio/x-flac":"audio/flac"}.get(mime,mime),owner,seconds,timeout=remaining,reserved_seconds=budget)
        text=result.get("text","")
        provider_duration=result.get("duration_ms")
        if not isinstance(text,str) or not 1<=len(text.strip())<=4000:
            raise ValueError("Empty transcript")
        if provider_duration is not None and (not isinstance(provider_duration,(int,float))
                or not math.isfinite(provider_duration) or abs(provider_duration/1000-seconds)>3):
            raise ValueError("Provider duration mismatch")
    except Exception as exc:
        release_job(factory,identifier.hex,token)
        # No raw provider error, audio or transcript included in logs/response.
        reason=safe_voice_failure(exc)
        return retry(reason,status=503)
    # A verified login or beta grant can expire or be revoked while the
    # provider is working. Do not persist its transcript after access is lost.
    try:
        require_voice(request)
    except BetaAccessRequired:
        release_job(factory,identifier.hex,token)
        raise
    for _ in range(4):
        with factory() as db:
            item=guest.owned(db,request,identifier.hex);state=guest.state_of(item)
            consented(state);check_turn(state,index)
            voice=state["voice"];job=voice.get("transcript_job") or {}
            now=utcnow()
            if job.get("token")!=token:raise HTTPException(409,"Transcription changed. Retry the microphone.")
            if now>=until:
                voice.pop("transcript_job",None);guest.save_state(db,item,state,guest.review_deadline(state))
                raise HTTPException(409,"Transcription took too long. Retry the microphone.")
            pending={"id":uuid4().hex,"index":index,"idempotency_key":key,
                "text":text.strip(),"duration_ms":round(seconds*1000),"language":"en",
                "recording_stopped_at":stopped.isoformat(),"created_at":now.isoformat(),
                "expires_at":(now+timedelta(minutes=10)).isoformat()}
            voice.pop("transcript_job",None);state["pending_transcript"]=pending
            if guest.save_review_state(db,item,state):return public_transcript(pending)
    raise HTTPException(409,"Could not confirm the saved transcript. Retry the microphone.")


@router.post("/voice/preview")
async def preview(request:Request,data:PreviewInput):
    obj=provider(request)
    token=guest.guest_token(request)
    if not token:raise HTTPException(409,"Open Configure before previewing a voice.")
    with request.app.state.session_factory() as db:
        user=guest.user_for(db,request)
        owner="user:"+str(user.id) if user else "guest:"+guest.digest(token)
    try:
        async with asyncio.timeout(15):
            audio,cached=await obj.speak("Welcome to your interview. Can you hear me clearly?",data.voice_id,"preview:"+guest.digest(token),owner=owner)
        require_voice(request)
        return Response(audio,media_type="audio/wav",headers={"X-Voice-Provider":"groq","X-Voice-Cache":"hit" if cached else "miss","Cache-Control":"no-store"})
    except BetaAccessRequired:raise
    except Exception as exc:return retry(safe_voice_failure(exc))


def question_speech(state,index,kind,voice_id):
    text=state["questions"][index]["text"]
    lead="" if kind=="repeat" else guest.interviewer_lead_in(state,index)
    if index==0:lead=lead.replace("I'm Alex,","I'm "+voice_id.title()+",",1)
    return (lead+" "+text).strip() if len(lead)<=120 else text


@router.post("/guest-interviews/{identifier}/voice/prefetch")
async def prefetch(request:Request,identifier:UUID,data:PrefetchInput):
    obj=provider(request)
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex);state=guest.state_of(item)
        consented(state)
        current=len(state["answers"])
        check_turn(state,current)
        if (not state.get("fast_interview") or data.index!=current+1
                or data.index>=len(state["questions"]) or int(state.get("served_up_to",-1))<current):
            raise HTTPException(409,"Only the next prepared question can be warmed.")
        voice=state["voice"]
        if voice.get("voice_id")!=data.voice_id:
            raise HTTPException(409,"Load the selected interviewer voice first.")
        text=question_speech(state,data.index,"question",data.voice_id)
        max_chars=getattr(obj,"chunk_chars",200)
        # At most one provider chunk per warmup; a dynamic/long question uses
        # the normal speak path. Never guess a probe from candidate data.
        if (not guest.stable_voice_slot(state,data.index) or len(text)>min(200,max_chars)
                or voice.get("prefetch_up_to",-1)>=data.index):
            return JSONResponse({"prepared":False,"index":data.index},headers={"Cache-Control":"no-store"})
        voice["prefetch_up_to"]=data.index
        owner=owner_key(db,request,item)
        if not guest.save_review_state(db,item,state):
            raise HTTPException(409,"The interview changed. Use normal playback.")
    try:
        async with asyncio.timeout(15):
            await obj.speak(text,data.voice_id,identifier.hex,owner=owner)
        require_voice(request)
        with request.app.state.session_factory() as db:
            state=guest.state_of(guest.owned(db,request,identifier.hex))
            consented(state)
        return JSONResponse({"prepared":True,"index":data.index},headers={"Cache-Control":"no-store"})
    except (HTTPException,BetaAccessRequired):raise
    except Exception:
        # Warmup is optional. Never disrupt or automatically retry the call.
        return JSONResponse({"prepared":False,"index":data.index},headers={"Cache-Control":"no-store"})


@router.post("/guest-interviews/{identifier}/voice/speak")
async def speak(request:Request,identifier:UUID,data:SpeakInput):
    obj=provider(request)
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex);state=guest.state_of(item)
        consented(state)
        index=len(state["answers"])
        if data.index!=index:raise HTTPException(409,"Interview question changed.")
        if data.kind=="closing":
            if not state["finished"]:raise HTTPException(409,"Interview is still active.")
            from app.integrations.studio_voice import CLOSING
            text=CLOSING
        else:
            check_turn(state,index)
            if int(state.get("served_up_to",-1))<index:raise HTTPException(409,"Load the current question first.")
            if data.kind=="opening" and index!=0:raise HTTPException(409,"Opening already completed.")
            text=question_speech(state,index,data.kind,data.voice_id)
        voice=state["voice"]
        owner=owner_key(db,request,item)
        selected=voice.get("voice_id")
        if selected and selected!=data.voice_id:raise HTTPException(409,"Selected interviewer voice changed.")
        if not selected:
            voice["voice_id"]=data.voice_id
            if not guest.save_review_state(db,item,state):raise HTTPException(409,"Voice preference changed. Retry.")
    try:
        async with asyncio.timeout(15):
            audio,cached=await obj.speak(text,data.voice_id,identifier.hex,owner=owner)
        # Access or consent revocation during synthesis must not return audio.
        require_voice(request)
        with request.app.state.session_factory() as db:
            latest=guest.state_of(guest.owned(db,request,identifier.hex))
            consented(latest)
            if latest["voice"].get("voice_id")!=data.voice_id or len(latest["answers"])!=index:
                raise HTTPException(409,"Interview question or voice changed.")
            if data.kind!="closing":
                check_turn(latest,index)
                if question_speech(latest,index,data.kind,data.voice_id)!=text:
                    raise HTTPException(409,"Interview question changed.")
        return Response(audio,media_type="audio/wav",headers={"X-Voice-Provider":"groq","X-Voice-Cache":"hit" if cached else "miss","Cache-Control":"no-store"})
    except (HTTPException,BetaAccessRequired):raise
    except Exception as exc:return retry(safe_voice_failure(exc))
