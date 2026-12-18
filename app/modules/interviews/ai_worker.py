"""Explicit, single-job worker orchestration. Not started by the application."""
import asyncio
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.db.models import AIQuestionJob, AdaptiveInterview, InterviewSession
from app.core.ai_usage import lock_usage_owner, reserve_attempts
from app.integrations.ai_provider import AIGateway, InvalidProviderOutput, ProviderUnavailable
from app.modules.interviews.ai_jobs import claim_question, load_claimed_context, finish_question, fail_question
from app.modules.interviews.adaptive import publish_question

class QuestionWorker:
    """Dedicated worker loop only; sync DB transactions never span provider awaits.

    Inject a trusted gateway and matching configuration. No automatic polling or
    external adapter is configured. Limit counts reserved attempts, not actual cost.
    """
    def __init__(self, factory, gateway: AIGateway, *, provider: str, model: str, daily_units: int=12):
        if type(daily_units) is not int or not 2 <= daily_units <= 1000:
            raise ValueError("Invalid daily unit limit")
        if not isinstance(provider,str) or not provider.strip() or len(provider)>60:
            raise ValueError("Invalid provider label")
        if not isinstance(model,str) or not model.strip() or len(model)>150:
            raise ValueError("Invalid model label")
        self.factory, self.gateway = factory, gateway
        self.provider, self.model, self.daily_units = provider, model, daily_units

    def _claim(self, job_id):
        with self.factory() as db:
            job=db.get(AIQuestionJob,job_id)
            if job is None:
                return "missing",None
            if (job.provider,job.model)!=(self.provider,self.model):
                return "configuration_mismatch",None
            if job.status!="queued":
                return job.status,None
            session=db.get(InterviewSession,job.session_id)
            if session is None:
                return "missing",None
            config=db.get(AdaptiveInterview,session.id)
            if config is None or (config.provider,config.model)!=(self.provider,self.model):
                return "configuration_mismatch",None
            owner=session.user_id
            # Serialize quota reservations for one owner on locking databases.
            if not lock_usage_owner(db,owner):
                return "missing",None
            token=claim_question(db,job_id)
            if token is None:
                return "busy",None
            # SQLite's claim write serializes writers; locking read on TiDB/MySQL
            # avoids stale repeatable-read snapshots. No refund on unknown outcomes.
            if not reserve_attempts(db,owner,f"ai:question:{job_id}",self.daily_units):
                db.rollback()
                return "quota_limited",None
            db.commit()
            return "claimed",token

    def _failure(self,job_id,token,uncertain):
        with self.factory() as db:
            changed=fail_question(db,job_id,token,uncertain=uncertain)
            db.commit()
            return ("uncertain" if uncertain else "failed") if changed else "claim_lost"

    def _publish(self,job_id):
        with self.factory() as db:
            job=db.get(AIQuestionJob,job_id)
            if job is None or job.status!="ready":
                return "not_ready"
            if (job.provider,job.model)!=(self.provider,self.model):
                return "configuration_mismatch"
            owner=db.scalar(select(InterviewSession.user_id).where(InterviewSession.id==job.session_id))
            publish_question(db,job.session_id,owner,job_id)
            db.commit()
            return "published"

    async def run(self,job_id):
        token=None
        try:
            state,token=self._claim(job_id)
            if state=="ready":
                return self._publish(job_id)
            if token is None:
                return state
            try:
                with self.factory() as db:
                    context=load_claimed_context(db,job_id,token)
            except (ValueError,LookupError):
                return self._failure(job_id,token,False)
            # Claim and usage reservation are committed; no DB connection held.
            try:
                result=await self.gateway.question(context)
            except InvalidProviderOutput:
                return self._failure(job_id,token,False)
            except ProviderUnavailable:
                return self._failure(job_id,token,True)
            except asyncio.CancelledError:
                try:
                    self._failure(job_id,token,True)
                except SQLAlchemyError:
                    pass # Durable running claim can be expired by recovery.
                raise
            # Stage validated output before publishing. If publication fails,
            # retry publication of ready output without calling provider again.
            with self.factory() as db:
                finish_question(db,job_id,token,result.model_dump())
                db.commit()
            token=None
            return self._publish(job_id)
        except SQLAlchemyError:
            return "storage_unavailable"
        except (ValueError,LookupError):
            if token is not None:
                try:
                    return self._failure(job_id,token,True)
                except SQLAlchemyError:
                    return "storage_unavailable"
            return "publication_conflict"
