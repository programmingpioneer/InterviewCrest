"""Explicit evaluation worker; no scheduler or external adapter is installed."""
import asyncio
from sqlalchemy.exc import SQLAlchemyError
from app.db.models import AIEvaluationJob, AdaptiveInterview, InterviewSession
from app.core.ai_usage import lock_usage_owner, reserve_attempts
from app.integrations.ai_provider import AIGateway, InvalidProviderOutput, ProviderUnavailable
from app.modules.evaluation.jobs import (claim_evaluation, load_evaluation_context,
    finish_evaluation, fail_evaluation)

class EvaluationWorker:
    def __init__(self, factory, gateway:AIGateway, *, provider:str, model:str, daily_units:int=12):
        if type(daily_units) is not int or not 2<=daily_units<=1000:
            raise ValueError("Invalid daily unit limit")
        if not isinstance(provider,str) or not provider.strip() or len(provider)>60:
            raise ValueError("Invalid provider label")
        if not isinstance(model,str) or not model.strip() or len(model)>150:
            raise ValueError("Invalid model label")
        self.factory,self.gateway=factory,gateway
        self.provider,self.model,self.daily_units=provider,model,daily_units

    def _claim(self,session_id):
        with self.factory() as db:
            job=db.get(AIEvaluationJob,session_id)
            if job is None:return "missing",None
            if (job.provider,job.model)!=(self.provider,self.model):
                return "configuration_mismatch",None
            if job.status!="queued":return job.status,None
            session=db.get(InterviewSession,session_id)
            config=db.get(AdaptiveInterview,session_id)
            if session is None:return "missing",None
            if config is None or (config.provider,config.model)!=(self.provider,self.model):
                return "configuration_mismatch",None
            if not lock_usage_owner(db,session.user_id):return "missing",None
            token=claim_evaluation(db,session_id)
            if token is None:return "busy",None
            if not reserve_attempts(db,session.user_id,f"ai:evaluation:{session_id}",self.daily_units):
                db.rollback()
                return "quota_limited",None
            db.commit()
            return "claimed",token

    def _failure(self,session_id,token,uncertain):
        with self.factory() as db:
            changed=fail_evaluation(db,session_id,token,uncertain=uncertain)
            db.commit()
            return ("uncertain" if uncertain else "failed") if changed else "claim_lost"

    async def run(self,session_id):
        token=None
        try:
            state,token=self._claim(session_id)
            if token is None:return state
            try:
                with self.factory() as db:
                    context=load_evaluation_context(db,session_id,token)
            except (ValueError,LookupError):
                return self._failure(session_id,token,False)
            # Provider call runs after committed reservation and closed DB session.
            try:
                report=await self.gateway.evaluate(context)
            except InvalidProviderOutput:
                return self._failure(session_id,token,False)
            except ProviderUnavailable:
                return self._failure(session_id,token,True)
            except asyncio.CancelledError:
                try:self._failure(session_id,token,True)
                except (SQLAlchemyError,ValueError):pass
                raise
            with self.factory() as db:
                finish_evaluation(db,session_id,token,report.model_dump())
                db.commit()
            return "completed"
        except SQLAlchemyError:
            # Unknown storage outcome: never redispatch; expiry can fence a running job.
            return "storage_unavailable"
        except (ValueError,LookupError):
            if token is not None:
                try:return self._failure(session_id,token,True)
                except (SQLAlchemyError,ValueError):return "storage_unavailable"
            return "evaluation_conflict"
