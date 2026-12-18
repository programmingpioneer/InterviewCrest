"""Explicitly enabled local fixture workflow; no real provider dispatch."""
from hashlib import sha256
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from app.db.models import AdaptiveInterview, AIQuestionJob, InterviewRequest, InterviewSession, User
from app.modules.auth.authorization import current_user
from app.modules.auth.router import db_session
from app.modules.interviews.adaptive import create_adaptive, submit_adaptive_answer, AdaptiveAnswer
from app.modules.interviews.router import serialize, transcript

router=APIRouter(prefix="/adaptive-interviews")

class CreateFixture(BaseModel):
    model_config=ConfigDict(extra="forbid", strict=True)
    category_id: int=Field(gt=0)
    level: Literal["student","entry","mid","senior"]
    language: Literal["en"]

def enabled(request):
    if getattr(request.app.state,"adaptive_fixture_enabled",False) is not True:
        raise HTTPException(503,"Adaptive practice is not enabled")

def owned(db,session_id,user_id):
    session=db.scalar(select(InterviewSession).join(AdaptiveInterview,
        AdaptiveInterview.session_id==InterviewSession.id).where(
        InterviewSession.id==session_id,InterviewSession.user_id==user_id,
        AdaptiveInterview.provider=="fixture",AdaptiveInterview.model=="offline"))
    if session is None:
        raise HTTPException(404,"Interview not found")
    return session

def state(db,session):
    turns=transcript(db,session.id)
    pending=None
    if session.status in ("created","in_progress") and len(turns) in (0,2,4):
        pending=db.scalar(select(AIQuestionJob.status).where(
            AIQuestionJob.session_id==session.id,AIQuestionJob.sequence==len(turns))) or "unavailable"
    return {"status":session.status,"turns":turns,"question_state":pending}

@router.post("",status_code=201)
def create(data:CreateFixture,request:Request,user:User=Depends(current_user),
           db=Depends(db_session),idempotency_key:UUID=Header(...)):
    enabled(request)
    key="ic:adaptive:"+sha256(f"{user.id}:{idempotency_key}".encode()).hexdigest()
    def replay():
        entry=db.scalar(select(InterviewRequest).where(InterviewRequest.operation_key==key,
                                                     InterviewRequest.user_id==user.id))
        if entry is None:return None
        session=owned(db,entry.session_id,user.id)
        if (session.category_id,session.level,session.language)!=(data.category_id,data.level,data.language):
            raise HTTPException(409,"Idempotency key used with different input")
        return serialize(session)
    prior=replay()
    if prior is not None:return prior
    if not request.app.state.interview_create_limiter.allow(user.id,10,3600):
        raise HTTPException(429,"Interview creation rate limit reached")
    try:
        session=create_adaptive(db,user.id,dict(data.model_dump(),provider="fixture",model="offline"))
        db.add(InterviewRequest(operation_key=key,user_id=user.id,session_id=session.id))
        db.commit()
        return serialize(session)
    except LookupError:
        db.rollback();raise HTTPException(404,"Account or category not found") from None
    except IntegrityError:
        db.rollback()
        prior=replay()
        if prior is not None:return prior
        raise HTTPException(409,"Conflicting creation request") from None
    except OperationalError:
        db.rollback();raise HTTPException(503,"Storage unavailable") from None

@router.get("/{session_id}/turns")
def read(session_id:int,request:Request,user:User=Depends(current_user),db=Depends(db_session)):
    enabled(request)
    return state(db,owned(db,session_id,user.id))

@router.post("/{session_id}/answers")
def answer(session_id:int,data:AdaptiveAnswer,request:Request,user:User=Depends(current_user),db=Depends(db_session)):
    enabled(request)
    owned(db,session_id,user.id)
    try:
        session=submit_adaptive_answer(db,session_id,user.id,data.model_dump())
        db.commit()
        return state(db,session)
    except LookupError:
        db.rollback();raise HTTPException(404,"Interview not found") from None
    except (ValueError,IntegrityError):
        db.rollback();raise HTTPException(409,"Answer conflicts with saved session; reload") from None
    except OperationalError:
        db.rollback();raise HTTPException(503,"Storage unavailable; retry same answer") from None
