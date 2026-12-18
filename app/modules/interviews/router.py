"""Local interview session API; no external provider calls."""
from typing import Literal
from uuid import UUID
from hashlib import sha256
from fastapi import APIRouter, Depends, HTTPException, Header, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from app.db.models import InterviewTurn, InterviewRequest, AdaptiveInterview
from app.db.models import Category, InterviewSession, User
from app.modules.auth.authorization import current_user
from app.modules.auth.router import db_session

router = APIRouter(prefix="/interviews")

class CreateInterview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category_id: int = Field(gt=0)
    level: Literal["student", "entry", "mid", "senior"]
    language: Literal["en", "ur"]

def serialize(session):
    return {"id": session.id, "category_id": session.category_id,
            "status": session.status, "level": session.level, "language": session.language}

@router.get("/categories")
def categories(user: User = Depends(current_user), db=Depends(db_session)):
    return [{"id": c.id, "slug": c.slug, "name": c.name}
            for c in db.scalars(select(Category).order_by(Category.name).limit(200))]

@router.post("", status_code=201)
def create(data: CreateInterview, request: Request, user: User = Depends(current_user), db=Depends(db_session),
           idempotency_key: UUID = Header(...)):
    key = "ic:create:" + sha256(f"{user.id}:{idempotency_key}".encode()).hexdigest()
    def replay():
        entry = db.scalar(select(InterviewRequest).where(InterviewRequest.operation_key == key, InterviewRequest.user_id == user.id))
        if entry is None:
            return None
        existing = db.get(InterviewSession, entry.session_id)
        if existing is None or existing.user_id != user.id:
            raise HTTPException(409, "Request no longer available")
        if (existing.category_id, existing.level, existing.language) != (data.category_id, data.level, data.language):
            raise HTTPException(409, "Idempotency key already used with different input")
        return serialize(existing)
    prior = replay()
    if prior is not None:
        return prior
    if db.get(Category, data.category_id) is None:
        raise HTTPException(404, "Category not found")
    if not request.app.state.interview_create_limiter.allow(user.id, 10, 3600):
        raise HTTPException(429, "Interview creation rate limit reached", headers={"Retry-After":"3600"})
    session = InterviewSession(user_id=user.id, category_id=data.category_id,
                               level=data.level, language=data.language, status="created")
    db.add(session)
    try:
        db.flush()
        db.add(InterviewRequest(operation_key=key, user_id=user.id, session_id=session.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        prior = replay()
        if prior is not None:
            return prior
        raise HTTPException(409, "Conflicting creation request")
    except OperationalError:
        db.rollback()
        raise HTTPException(503, "Database temporarily unavailable; retry", headers={"Retry-After":"1"})
    return serialize(session)

@router.get("")
def list_interviews(user: User = Depends(current_user), db=Depends(db_session)):
    rows = db.scalars(select(InterviewSession).where(InterviewSession.user_id == user.id)
                      .order_by(InterviewSession.id.desc()).limit(50))
    return [serialize(row) for row in rows]

@router.get("/{session_id}")
def retrieve(session_id: int, user: User = Depends(current_user), db=Depends(db_session)):
    session = db.scalar(select(InterviewSession).where(
        InterviewSession.id == session_id, InterviewSession.user_id == user.id))
    if session is None:
        raise HTTPException(404, "Interview not found")
    return serialize(session)

# Scripted local practice only. Questions originate on the server.

QUESTIONS = (
    "Tell me about yourself and your career goals.",
    "Describe a challenge you faced and how you handled it.",
    "How do you approach learning a new skill?",
)

class AnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sequence: int = Field(ge=0, le=4, multiple_of=2)
    answer: str = Field(min_length=1, max_length=4000)

def owned_session(db, session_id, user_id):
    session = db.scalar(select(InterviewSession).where(
        InterviewSession.id == session_id, InterviewSession.user_id == user_id))
    if session is None:
        raise HTTPException(404, "Interview not found")
    return session

def transcript(db, session_id):
    return [{"sequence": t.sequence, "speaker": t.speaker, "content": t.content}
            for t in db.scalars(select(InterviewTurn).where(
                InterviewTurn.session_id == session_id).order_by(InterviewTurn.sequence))]

@router.get("/{session_id}/turns")
def read_turns(session_id: int, user: User = Depends(current_user), db=Depends(db_session)):
    session = owned_session(db, session_id, user.id)
    return {"status": session.status, "turns": transcript(db, session_id)}

@router.post("/{session_id}/start")
def start(session_id: int, user: User = Depends(current_user), db=Depends(db_session)):
    session = owned_session(db, session_id, user.id)
    if db.get(AdaptiveInterview, session_id) is not None:
        raise HTTPException(409, "Adaptive practice is not enabled through this route")
    if session.status == "in_progress":
        return {"status": session.status, "turns": transcript(db, session_id)}
    if session.language != "en":
        raise HTTPException(409, "Scripted practice currently supports English only")
    changed = db.execute(update(InterviewSession).where(
        InterviewSession.id == session_id, InterviewSession.user_id == user.id,
        InterviewSession.status == "created").values(status="in_progress"))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Interview already started or unavailable")
    db.add(InterviewTurn(session_id=session_id, sequence=0, speaker="ai", content=QUESTIONS[0]))
    db.commit()
    return {"status": "in_progress", "turns": transcript(db, session_id)}

@router.post("/{session_id}/answers")
def answer(session_id: int, data: AnswerInput, user: User = Depends(current_user), db=Depends(db_session)):
    session = owned_session(db, session_id, user.id)
    if db.get(AdaptiveInterview, session_id) is not None:
        raise HTTPException(409, "Adaptive practice is not enabled through this route")
    turns = transcript(db, session_id)
    previous = next((t for t in turns if t["sequence"] == data.sequence+1), None)
    if previous is not None:
        if previous["speaker"] == "candidate" and previous["content"] == data.answer:
            return {"status": session.status, "turns": turns}
        raise HTTPException(409, "Answer already recorded with different content")
    if session.status != "in_progress":
        raise HTTPException(409, "Interview is not accepting answers")
    if not turns or turns[-1]["sequence"] != data.sequence or turns[-1]["speaker"] != "ai":
        raise HTTPException(409, "Question is no longer current")
    db.add(InterviewTurn(session_id=session_id, sequence=data.sequence+1, speaker="candidate", content=data.answer))
    next_index = data.sequence//2+1
    status = "in_progress"
    if next_index < len(QUESTIONS):
        db.add(InterviewTurn(session_id=session_id, sequence=data.sequence+2, speaker="ai", content=QUESTIONS[next_index]))
    else:
        session.status = status = "submitted"
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Conflicting answer submission; reload transcript")
    except OperationalError:
        db.rollback()
        raise HTTPException(503, "Database temporarily unavailable; retry", headers={"Retry-After":"1"})
    return {"status": status, "turns": transcript(db, session_id)}
