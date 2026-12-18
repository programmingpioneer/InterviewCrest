"""Internal durable question jobs. No route activation or provider calls here."""
from datetime import timedelta
from hashlib import sha256
import json
from uuid import uuid4
from sqlalchemy import select, update
from app.db.models import AdaptiveInterview, AIQuestionJob, Category, InterviewSession, InterviewTurn, utcnow
from app.integrations.ai_provider import PracticeContext, Turn, QuestionOutput

def _snapshot(db, session_id, user_id):
    row = db.execute(select(InterviewSession, Category.name).join(
        Category, Category.id == InterviewSession.category_id).where(
        InterviewSession.id == session_id, InterviewSession.user_id == user_id)).one_or_none()
    if row is None:
        raise LookupError("Interview not found")
    session, role = row
    if db.get(AdaptiveInterview, session_id) is None:
        raise ValueError("Not an adaptive interview")
    turns = tuple(Turn(sequence=t.sequence, speaker=t.speaker, content=t.content)
                  for t in db.scalars(select(InterviewTurn).where(
                      InterviewTurn.session_id == session_id).order_by(InterviewTurn.sequence).limit(7)))
    sequence = len(turns)
    if (sequence not in (0, 2, 4) or session.status != ("created" if sequence == 0 else "in_progress")
        or any(t.sequence != i or t.speaker != ("ai" if i % 2 == 0 else "candidate")
               or not t.content.strip() for i,t in enumerate(turns))):
        raise ValueError("Interview is not waiting for a question")
    ctx = PracticeContext(role=role, level=session.level, language=session.language, turns=turns)
    digest = sha256(json.dumps(ctx.model_dump(mode="json"), sort_keys=True,
                               separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    return sequence, ctx, digest

def reserve_question(db, session_id, user_id, *, provider, model):
    """Caller commits before any provider work. Unique-key conflict requires rollback/reload."""
    if not isinstance(provider,str) or not 1 <= len(provider) <= 60 or not provider.strip():
        raise ValueError("Invalid provider label")
    if not isinstance(model,str) or not 1 <= len(model) <= 150 or not model.strip():
        raise ValueError("Invalid model label")
    sequence, _, digest = _snapshot(db, session_id, user_id)
    config = db.get(AdaptiveInterview, session_id)
    if (provider, model) != (config.provider, config.model):
        raise ValueError("Provider configuration mismatch")
    prior = db.scalar(select(AIQuestionJob).where(AIQuestionJob.session_id == session_id,
                                                 AIQuestionJob.sequence == sequence))
    if prior is not None:
        if (prior.context_digest, prior.provider, prior.model) != (digest, provider, model):
            raise ValueError("Question reservation conflict")
        return prior
    job = AIQuestionJob(session_id=session_id, sequence=sequence, context_digest=digest,
                        provider=provider, model=model, status="queued")
    db.add(job)
    db.flush()
    return job

def claim_question(db, job_id):
    """Single atomic claim; caller commits before dispatch. None means already claimed."""
    token = uuid4().hex
    changed = db.execute(update(AIQuestionJob).where(
        AIQuestionJob.id == job_id, AIQuestionJob.status == "queued").values(
        status="running", claim_token=token, claimed_at=utcnow()))
    return token if changed.rowcount == 1 else None

def load_claimed_context(db, job_id, token):
    """Return bounded context only for the committed worker claim."""
    job = db.scalar(select(AIQuestionJob).where(AIQuestionJob.id == job_id,
        AIQuestionJob.status == "running", AIQuestionJob.claim_token == token))
    if job is None:
        raise LookupError("Question claim unavailable")
    owner = db.scalar(select(InterviewSession.user_id).where(InterviewSession.id == job.session_id))
    config = db.get(AdaptiveInterview, job.session_id)
    if config is None or (config.provider, config.model) != (job.provider, job.model):
        raise ValueError("Provider configuration mismatch")
    sequence, ctx, digest = _snapshot(db, job.session_id, owner)
    if (sequence, digest) != (job.sequence, job.context_digest):
        raise ValueError("Question context changed")
    return ctx

def finish_question(db, job_id, token, output):
    """Persist validated output, not a transcript turn. Activation is a separate phase."""
    ctx = load_claimed_context(db, job_id, token)
    question = QuestionOutput.model_validate(output).question
    normalize = lambda s: " ".join(s.casefold().split())
    if any(normalize(t.content) == normalize(question) for t in ctx.turns if t.speaker == "ai"):
        raise ValueError("Repeated question")
    changed = db.execute(update(AIQuestionJob).where(AIQuestionJob.id == job_id,
        AIQuestionJob.status == "running", AIQuestionJob.claim_token == token).values(
        status="ready", question=question, finished_at=utcnow(), claim_token=None))
    if changed.rowcount != 1:
        raise ValueError("Question claim no longer active")

def fail_question(db, job_id, token, *, uncertain=True):
    """No automatic redispatch; unknown external outcomes are terminal until reviewed."""
    changed = db.execute(update(AIQuestionJob).where(AIQuestionJob.id == job_id,
        AIQuestionJob.status == "running", AIQuestionJob.claim_token == token).values(
        status="uncertain" if uncertain else "failed", finished_at=utcnow(), claim_token=None))
    return changed.rowcount == 1

def expire_claims(db, *, age_seconds=120):
    if type(age_seconds) is not int or not 120 <= age_seconds <= 86400:
        raise ValueError("Invalid claim expiry")
    changed = db.execute(update(AIQuestionJob).where(AIQuestionJob.status == "running",
        AIQuestionJob.claimed_at <= utcnow()-timedelta(seconds=age_seconds)).values(
        status="uncertain", finished_at=utcnow(), claim_token=None))
    return changed.rowcount
