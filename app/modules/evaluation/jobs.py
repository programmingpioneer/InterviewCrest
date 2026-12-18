"""Durable evaluation lifecycle. Internal only; no provider dispatch."""
import json
from datetime import timedelta
from hashlib import sha256
from uuid import uuid4
from sqlalchemy import select,update
from app.db.models import AIEvaluationJob,AdaptiveInterview,Category,InterviewSession,InterviewTurn,utcnow
from app.integrations.ai_provider import PracticeContext,Turn
from app.modules.evaluation.service import _persist_report

def _context(db,session_id,user_id):
    row=db.execute(select(InterviewSession,Category.name).join(
        Category,Category.id==InterviewSession.category_id).where(
        InterviewSession.id==session_id,InterviewSession.user_id==user_id)).one_or_none()
    if row is None:raise LookupError("Interview not found")
    session,role=row
    config=db.get(AdaptiveInterview,session_id)
    if config is None:raise ValueError("Not an adaptive interview")
    turns=tuple(Turn(sequence=t.sequence,speaker=t.speaker,content=t.content)
                for t in db.scalars(select(InterviewTurn).where(
                    InterviewTurn.session_id==session_id).order_by(InterviewTurn.sequence).limit(7)))
    if [(t.sequence,t.speaker) for t in turns]!=[(i,"ai" if i%2==0 else "candidate") for i in range(6)] or any(not t.content.strip() for t in turns):
        raise ValueError("Incomplete transcript")
    ctx=PracticeContext(role=role,level=session.level,language=session.language,turns=turns)
    digest=sha256(json.dumps(ctx.model_dump(mode="json"),sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()
    return session,config,ctx,digest

def _lock_session(db,session_id):
    return db.scalar(select(InterviewSession).where(InterviewSession.id==session_id)
                     .with_for_update().execution_options(populate_existing=True))

def reserve_evaluation(db,session_id,user_id):
    """Idempotent reservation for a complete owned adaptive transcript."""
    session=_lock_session(db,session_id)
    if session is None or session.user_id!=user_id:raise LookupError("Interview not found")
    session,config,_,digest=_context(db,session_id,user_id)
    prior=db.get(AIEvaluationJob,session_id)
    if prior is not None:
        if (prior.provider,prior.model,prior.context_digest)!=(config.provider,config.model,digest):
            raise ValueError("Evaluation context changed")
        return prior
    if session.status!="submitted":raise ValueError("Interview not submitted")
    job=AIEvaluationJob(session_id=session_id,provider=config.provider,model=config.model,
                        rubric="general-practice-v1",context_digest=digest,status="queued")
    db.add(job);db.flush()
    return job

def claim_evaluation(db,session_id):
    """Commit before dispatch; quota reservation must share this transaction."""
    session=_lock_session(db,session_id)
    if session is None or session.status!="submitted":return None
    token=uuid4().hex
    changed=db.execute(update(AIEvaluationJob).where(AIEvaluationJob.session_id==session_id,
        AIEvaluationJob.status=="queued").values(status="running",claim_token=token,claimed_at=utcnow()))
    if changed.rowcount!=1:return None
    changed=db.execute(update(InterviewSession).where(InterviewSession.id==session_id,
        InterviewSession.status=="submitted").values(status="evaluating"))
    if changed.rowcount!=1:raise ValueError("Session state changed; rollback required")
    return token

def load_evaluation_context(db,session_id,token):
    job=db.scalar(select(AIEvaluationJob).where(AIEvaluationJob.session_id==session_id,
        AIEvaluationJob.status=="running",AIEvaluationJob.claim_token==token))
    if job is None:raise LookupError("Evaluation claim unavailable")
    owner=db.scalar(select(InterviewSession.user_id).where(InterviewSession.id==session_id))
    session,config,ctx,digest=_context(db,session_id,owner)
    if session.status!="evaluating" or (job.provider,job.model,job.context_digest)!=(config.provider,config.model,digest):
        raise ValueError("Evaluation context changed")
    return ctx

def finish_evaluation(db,session_id,token,raw):
    """Report, session completion and job provenance commit together."""
    session=_lock_session(db,session_id)
    if session is None:raise LookupError("Interview not found")
    load_evaluation_context(db,session_id,token)
    # Fence the claim before report writes; caller rolls back on any failure.
    changed=db.execute(update(AIEvaluationJob).where(AIEvaluationJob.session_id==session_id,
        AIEvaluationJob.status=="running",AIEvaluationJob.claim_token==token).values(
        status="completed",claim_token=None,finished_at=utcnow()))
    if changed.rowcount!=1:raise ValueError("Evaluation claim lost")
    return _persist_report(db,session_id,session.user_id,raw,allowed=("evaluating",))

def fail_evaluation(db,session_id,token,*,uncertain=True):
    session=_lock_session(db,session_id)
    if session is None or session.status!="evaluating":return False
    changed=db.execute(update(AIEvaluationJob).where(AIEvaluationJob.session_id==session_id,
        AIEvaluationJob.status=="running",AIEvaluationJob.claim_token==token).values(
        status="uncertain" if uncertain else "failed",claim_token=None,finished_at=utcnow()))
    if changed.rowcount!=1:return False
    changed=db.execute(update(InterviewSession).where(InterviewSession.id==session_id,
        InterviewSession.status=="evaluating").values(status="evaluation_failed"))
    if changed.rowcount!=1:raise ValueError("Session state changed; rollback required")
    return True

def expire_evaluation(db,session_id,*,age_seconds=120):
    if type(age_seconds) is not int or not 120<=age_seconds<=86400:raise ValueError("Invalid expiry")
    session=_lock_session(db,session_id)
    if session is None or session.status!="evaluating":return False
    job=db.scalar(select(AIEvaluationJob).where(AIEvaluationJob.session_id==session_id,
        AIEvaluationJob.status=="running",AIEvaluationJob.claimed_at<=utcnow()-timedelta(seconds=age_seconds)))
    return False if job is None else fail_evaluation(db,session_id,job.claim_token)
