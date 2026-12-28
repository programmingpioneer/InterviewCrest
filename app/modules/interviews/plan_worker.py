"""Durable guest plan preparation; stored fallback and revision-fenced leases."""
import asyncio
import logging
import secrets
from datetime import timedelta

from sqlalchemy import select
from app.db.models import GuestInterview, utcnow
from app.integrations.guest_agents import owner_scope
from . import guest
from app.core.beta_access import session_allowed
from .custom_role import custom_questions_llm
from .guest_blueprint import prepared_blueprint

_LOG=logging.getLogger(__name__)


def new_job(state):
    now=utcnow()
    state["plan_status"]="pending"
    state["plan_job"]={"status":"pending","attempts":0,"lease_until":now.isoformat(),
        "deadline":(now+timedelta(seconds=60)).isoformat(),"token":None}
    state["interview_blueprint"]["status"]="pending"


def finalize(state,questions=None):
    generated=bool(questions and questions[0].get("source")=="adaptive")
    if generated:
        state["questions"]=questions
        state["plan_version"]="cloud-custom-v1"
    state["plan_status"]="ready"
    state["plan_fallback"]=not generated
    state["interview_blueprint"]=prepared_blueprint(state,"cloud-ai-generated" if generated else "custom-prepared")
    state["plan_job"].update(status="ready",token=None)


def _claim(factory,identifier,agents,gate=None):
    with factory() as db:
        item=db.get(GuestInterview,identifier)
        if not item or item.expires_at<=utcnow():return None
        state=guest.state_of(item)
        job=state.get("plan_job") or {}
        if state.get("plan_status")!="pending":return None
        now=utcnow()
        deadline=guest.parse_review_time(job.get("deadline"))
        lease=guest.parse_review_time(job.get("lease_until"))
        if not deadline or deadline<=now or job.get("attempts",0)>=3 or not getattr(agents,"cloud_plan_enabled",False) or not state.get("cloud_text_consent") or not session_allowed(gate,agents,state,identifier):
            finalize(state)
            guest.save_review_state(db,item,state)
            return None
        if job.get("status")=="processing" and lease and lease>now:return None
        if job.get("status")=="pending" and lease and lease>now:return None
        token=secrets.token_hex(16)
        job.update(status="processing",token=token,attempts=int(job.get("attempts",0))+1,
                   lease_until=min(deadline,now+timedelta(seconds=30)).isoformat())
        if guest.save_review_state(db,item,state):
            return state,token,item.owner_digest


def _finish(factory,identifier,token,questions):
    for _ in range(5):
        with factory() as db:
            item=db.get(GuestInterview,identifier)
            if not item or item.expires_at<=utcnow():return
            state=guest.state_of(item)
            job=state.get("plan_job") or {}
            if state.get("plan_status")!="pending" or job.get("token")!=token:return
            deadline=guest.parse_review_time(job.get("deadline"))
            lease=guest.parse_review_time(job.get("lease_until"))
            if not deadline or not lease or min(deadline,lease)<=utcnow():
                questions=None
            finalize(state,questions)
            if guest.save_review_state(db,item,state):return


async def process_pending_plans(factory,agents,limit=5,gate=None):
    with factory() as db:
        ids=list(db.scalars(select(GuestInterview.id).where(
            GuestInterview.expires_at>utcnow(),GuestInterview.claimed_session_id.is_(None),
            GuestInterview.state.contains('"plan_status":"pending"')).order_by(
            GuestInterview.created_at,GuestInterview.id).limit(limit)))
    for identifier in ids:
        try:
            work=_claim(factory,identifier,agents,gate)
            if not work:continue
            state,token,digest=work
            job=state["plan_job"]
            until=guest.parse_review_time(job["lease_until"])
            plan=None
            try:
                if not session_allowed(gate,agents,state,identifier):
                    _finish(factory,identifier,token,None)
                    continue
                remaining=max(0,(until-utcnow()).total_seconds())
                async with asyncio.timeout(remaining):
                    with owner_scope(state.get("ai_owner") or "guest:"+digest):
                        plan=await custom_questions_llm(agents,state["role"],state["level"],state["focus"],
                            state["duration_seconds"],state.get("interview_context",""),
                            (state.get("focus_tracks") or [""])[0])
            except Exception:
                _LOG.warning("Guest plan generation unavailable; using prepared fallback")
            _finish(factory,identifier,token,plan)
        except Exception:
            _LOG.warning("Guest plan worker could not process an attempt; lease recovery remains active")


def wake_plan_worker(app):
    loop=getattr(app.state,"plan_loop",None)
    event=getattr(app.state,"plan_wake",None)
    if loop and event and not loop.is_closed():
        loop.call_soon_threadsafe(event.set)


async def plan_recovery_loop(app):
    app.state.plan_loop=asyncio.get_running_loop()
    app.state.plan_wake=asyncio.Event()
    while True:
        try:
            await process_pending_plans(app.state.session_factory,app.state.guest_agents,gate=getattr(app.state,'beta_gate',None))
        except Exception:
            _LOG.warning("Guest plan recovery unavailable")
        try:
            await asyncio.wait_for(app.state.plan_wake.wait(),5)
        except TimeoutError:
            pass
        app.state.plan_wake.clear()
