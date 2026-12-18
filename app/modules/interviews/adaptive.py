"""Internal adaptive lifecycle. No public activation, network or synthetic AI."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from app.db.models import AdaptiveInterview, AIQuestionJob, Category, InterviewSession, InterviewTurn, User
from app.modules.interviews.ai_jobs import reserve_question, _snapshot
from app.modules.evaluation.jobs import reserve_evaluation

class AdaptiveConfig(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    category_id: int = Field(gt=0)
    level: Literal["student","entry","mid","senior"]
    language: Literal["en","ur"]
    provider: str = Field(min_length=1,max_length=60)
    model: str = Field(min_length=1,max_length=150)

class AdaptiveAnswer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    sequence: Literal[0,2,4]
    answer: str = Field(min_length=1,max_length=4000)

def _owned(db, session_id, user_id):
    session=db.scalar(select(InterviewSession).where(
        InterviewSession.id==session_id, InterviewSession.user_id==user_id).with_for_update())
    if session is None:
        raise LookupError("Interview not found")
    config=db.get(AdaptiveInterview,session_id)
    if config is None:
        raise ValueError("Not an adaptive interview")
    return session,config

def create_adaptive(db, user_id, raw):
    """Internal only; caller owns transaction and future create-idempotency/usage gate."""
    config=AdaptiveConfig.model_validate(raw)
    if db.get(User,user_id) is None or db.get(Category,config.category_id) is None:
        raise LookupError("Account or category not found")
    session=InterviewSession(user_id=user_id,category_id=config.category_id,
                             level=config.level,language=config.language,status="created")
    db.add(session);db.flush()
    db.add(AdaptiveInterview(session_id=session.id,provider=config.provider,model=config.model))
    db.flush()
    reserve_question(db,session.id,user_id,provider=config.provider,model=config.model)
    return session

def submit_adaptive_answer(db,session_id,user_id,raw):
    """Answer and next job share one transaction. Caller commits or rolls back."""
    data=AdaptiveAnswer.model_validate(raw)
    session,config=_owned(db,session_id,user_id)
    turns=list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id==session_id)
                         .order_by(InterviewTurn.sequence).limit(7)))
    previous=next((t for t in turns if t.sequence==data.sequence+1),None)
    if previous is not None:
        if previous.speaker!="candidate" or previous.content!=data.answer:
            raise ValueError("Conflicting answer replay")
        return session
    if session.status!="in_progress" or len(turns)!=data.sequence+1 or any(
        t.sequence!=i or t.speaker!=("ai" if i%2==0 else "candidate") for i,t in enumerate(turns)):
        raise ValueError("Question is not current")
    db.add(InterviewTurn(session_id=session_id,sequence=data.sequence+1,speaker="candidate",content=data.answer))
    db.flush()
    if data.sequence==4:
        changed=db.execute(update(InterviewSession).where(InterviewSession.id==session_id,
            InterviewSession.status=="in_progress").values(status="submitted"))
        if changed.rowcount!=1:
            raise ValueError("Session state changed")
        reserve_evaluation(db,session_id,user_id)
    else:
        reserve_question(db,session_id,user_id,provider=config.provider,model=config.model)
    return session

def publish_question(db,session_id,user_id,job_id):
    """Publish a previously validated ready job exactly once; no external work."""
    session,config=_owned(db,session_id,user_id)
    job=db.scalar(select(AIQuestionJob).where(AIQuestionJob.id==job_id,
        AIQuestionJob.session_id==session_id,AIQuestionJob.status=="ready"))
    if job is None or (job.provider,job.model)!=(config.provider,config.model):
        raise ValueError("Question unavailable")
    prior=db.scalar(select(InterviewTurn).where(InterviewTurn.session_id==session_id,
                                                InterviewTurn.sequence==job.sequence))
    if prior is not None:
        if prior.speaker!="ai" or prior.content!=job.question:
            raise ValueError("Conflicting published question")
        return prior
    sequence,_,digest=_snapshot(db,session_id,user_id)
    if (sequence,digest)!=(job.sequence,job.context_digest):
        raise ValueError("Question context changed")
    if sequence==0:
        changed=db.execute(update(InterviewSession).where(InterviewSession.id==session_id,
            InterviewSession.status=="created").values(status="in_progress"))
        if changed.rowcount!=1:
            raise ValueError("Session state changed")
    turn=InterviewTurn(session_id=session_id,sequence=sequence,speaker="ai",content=job.question)
    db.add(turn);db.flush()
    return turn
