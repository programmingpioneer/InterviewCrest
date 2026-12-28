"""Bounded same-origin speech for an explicitly configured studio provider."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from app.integrations.studio_voice import GREETING, CLOSING, VoiceUnavailable, VOICES
from . import guest

router=APIRouter(prefix="/api/v1")

class VoiceInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    voice:Literal["studio:alex","studio:maya"]
    rate:Literal["0.85","1","1.15","1.25"]="1"

class TurnVoiceInput(VoiceInput):
    index:int=Field(ge=0,le=14,strict=True)
    lead:bool=Field(default=True,strict=True)
    closing:bool=Field(default=False,strict=True)

def provider(request):
    configured=getattr(request.app.state,"studio_voice_provider",None)
    if configured is None:
        raise HTTPException(503,"Studio voice unavailable")
    return configured

def limit(request, key, cap):
    limiter=getattr(request.app.state,"studio_voice_limiter",None)
    peer=request.client.host if request.client else "unknown"
    if limiter is None or not limiter.allow((key,peer),cap,60):
        raise HTTPException(429,"Voice request limit reached")

def render(request, data, text):
    try:
        return provider(request).synthesize(data.voice,data.rate,text)
    except VoiceUnavailable:
        raise HTTPException(503,"Studio voice temporarily unavailable") from None

@router.get("/studio-voices")
def studio_voices(request:Request):
    configured=getattr(request.app.state,"studio_voice_provider",None)
    return {"voices":configured.catalog() if configured else []}

@router.post("/studio-voice/preview")
def preview(request:Request,data:VoiceInput):
    provider(request)
    limit(request,"studio-preview",10)
    return render(request,data,GREETING)

@router.post("/guest-interviews/{identifier}/voice")
def turn_voice(request:Request,identifier:UUID,data:TurnVoiceInput):
    provider(request)
    # Only the owner can obtain the current server-derived prompt. Never accept
    # arbitrary strings, candidate audio, transcripts, or other prompt indices.
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex)
        state=guest.state_of(item)
        index=len(state["answers"])
        if data.index!=index:
            raise HTTPException(409,"Interview question changed")
        if data.closing:
            if not state["finished"]:
                raise HTTPException(409,"Interview is still active")
            text=CLOSING
        else:
            if state["finished"] or index>=len(state["questions"]):
                raise HTTPException(409,"Interview finished")
            question=state["questions"][index]["text"]
            lead=guest.interviewer_lead_in(state,index) if data.lead else ""
            if index==0:
                lead=lead.replace("I'm Alex,",f"I'm {VOICES[data.voice]['name']},",1)
            if data.lead and index==guest.turn_count(state)-1:
                lead=("One last question. "+lead).strip()
            text=(lead+" "+question).strip() if len(lead)<=120 else question
    # Release the database session before speech generation.
    limit(request,"studio-turn",30)
    return render(request,data,text)
