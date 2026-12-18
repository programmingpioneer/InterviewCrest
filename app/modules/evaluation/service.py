"""Validated evaluation storage. No external AI or synthetic scores in the app."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from app.db.models import InterviewSession, InterviewTurn, Evaluation, AdaptiveInterview

class AnswerFeedback(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    sequence: int = Field(ge=1, le=5)
    evidence: str = Field(min_length=1, max_length=500)
    feedback: str = Field(min_length=1, max_length=1000)

class EvaluationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    rubric: Literal["general-practice-v1"]
    overall: int = Field(ge=0, le=100)
    communication: int = Field(ge=0, le=100)
    technical: None = None
    strengths: list[str] = Field(min_length=1, max_length=5)
    improvements: list[str] = Field(min_length=1, max_length=5)
    next_steps: list[str] = Field(min_length=1, max_length=5)
    answers: list[AnswerFeedback] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def validate_feedback(self):
        if sorted(a.sequence for a in self.answers) != [1,3,5]:
            raise ValueError("Exactly one feedback entry per answer required")
        for items in (self.strengths,self.improvements,self.next_steps):
            if any(not text.strip() or len(text)>500 for text in items):
                raise ValueError("Feedback text must be nonempty and bounded")
        return self

def save_report(db, session_id: int, user_id: int, raw: dict):
    """Legacy internal report storage; adaptive reports require a claimed job."""
    session = db.scalar(select(InterviewSession).where(
        InterviewSession.id==session_id, InterviewSession.user_id==user_id).with_for_update())
    if session is None:
        raise LookupError("Interview not found")
    if db.get(AdaptiveInterview,session_id) is not None:
        raise ValueError("Adaptive evaluation requires a managed job")
    return _persist_report(db,session_id,user_id,raw,allowed=("submitted","evaluation_failed"))

def _persist_report(db, session_id, user_id, raw, *, allowed):
    """Internal transaction helper; caller owns commit/rollback."""
    report = EvaluationReport.model_validate(raw)
    session = db.scalar(select(InterviewSession).where(
        InterviewSession.id==session_id, InterviewSession.user_id==user_id))
    if session is None:
        raise LookupError("Interview not found")
    if session.status not in allowed:
        raise ValueError("Interview is not ready for evaluation")
    turns = list(db.scalars(select(InterviewTurn).where(
        InterviewTurn.session_id==session_id).order_by(InterviewTurn.sequence).limit(7)))
    if [(t.sequence,t.speaker) for t in turns] != [(i,"ai" if i%2==0 else "candidate") for i in range(6)]:
        raise ValueError("Incomplete transcript")
    for feedback in report.answers:
        if feedback.evidence not in turns[feedback.sequence].content:
            raise ValueError("Evidence must occur in the candidate answer")
    changed = db.execute(update(InterviewSession).where(
        InterviewSession.id==session_id, InterviewSession.user_id==user_id,
        InterviewSession.status.in_(allowed)).values(status="completed"))
    if changed.rowcount != 1:
        raise ValueError("Concurrent evaluation conflict")
    db.add(Evaluation(session_id=session_id,version=1,score=report.overall,feedback=report.model_dump_json()))
    db.flush()
    return report
