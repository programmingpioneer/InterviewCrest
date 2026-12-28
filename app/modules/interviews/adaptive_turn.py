"""Bounded next-question preparation; never holds a DB transaction during AI."""
import asyncio
import copy
import math
import os
from datetime import timedelta

from app.db.models import GuestInterview, utcnow
from app.integrations.guest_agents import owner_scope
from . import guest
from app.core.beta_access import session_allowed


def deadline_seconds():
    try:
        value = float(os.getenv("IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS", "4"))
    except ValueError:
        return 4.0
    return min(8.0, value) if math.isfinite(value) and value >= 0 else 4.0


def eligible(state, index):
    if state["finished"] or not 0 <= index < len(state["questions"]):
        return False
    question = state["questions"][index]
    # Frozen curated rubrics cannot be replaced by uncalibrated model criteria.
    return (question.get("kind") == "follow-up"
            and int(state.get("served_up_to", -1)) < index
            and not any(question.get(k) for k in ("reference_rule","extended_rule","probe_rubrics")))


def preparing(state, now=None):
    job = state.get("next_question_pending")
    if not isinstance(job, dict):
        return False
    until = guest.parse_review_time(job.get("until"))
    return bool(until and (now or utcnow()) < until and not state["finished"])


def clear_preparing(state, *, status="fallback"):
    job = state.pop("next_question_pending", None)
    if not job:
        return
    index = job["index"] - 1
    if 0 <= index < len(state["answers"]):
        row = state["answers"][index]
        if row.get("review_until") == job["marker"]:
            guest.finish_review(row, status)
    if not state["finished"] and guest.timed(state):
        # The next speaking clock has not started; give the normal thinking window.
        guest.set_turn_clock(state)


def expire_if_needed(state):
    if state.get("next_question_pending") and not preparing(state):
        clear_preparing(state)
        return True
    return False


def apply_result(factory, identifier, marker, index, suggested, reviewed):
    """CAS against persisted state. Expired/stale results can never alter a turn."""
    for _ in range(5):
        with factory() as db:
            item = db.get(GuestInterview, identifier)
            if item is None or item.expires_at <= utcnow() and item.claimed_session_id is None:
                return False
            state = guest.state_of(item)
            job = state.get("next_question_pending")
            if not job or job.get("marker") != marker or job.get("index") != index:
                return False
            accepted = preparing(state) and len(state["answers"]) == index and eligible(state,index)
            if accepted and reviewed:
                target = state["answers"][index-1]
                # The agent already validates evidence; preserve independent reference grades.
                for key in ("clarity","model_evidence","ai_reference_feedback"):
                    if key in reviewed:
                        target[key]=reviewed[key]
            if accepted and suggested:
                state["questions"][index] = {**suggested, "kind":"follow-up",
                    "source":"adaptive", "guidance":"Explain your action, reasoning and verification. AI-generated follow-up, uncalibrated."}
            clear_preparing(state, status="complete" if accepted and reviewed else "fallback")
            if guest.save_review_state(db,item,state):
                return bool(accepted and suggested)
    return False


async def prepare_next(factory, agents, identifier, marker, state, count, gate=None):
    private = copy.deepcopy(state)
    index=count+1
    before=private["questions"][index]
    chosen=review=None
    try:
        until=guest.parse_review_time(private["next_question_pending"]["until"])
        remaining=(until-utcnow()).total_seconds()
        if remaining>0 and session_allowed(gate,agents,private,identifier):
            async with asyncio.timeout(remaining):
                with owner_scope(private.get("ai_owner")):
                    if await agents.improve_turn(private,count):
                        review=private["answers"][count]
                        after=private["questions"][index]
                        if after != before and after.get("source")=="adaptive":
                            chosen=after
    except Exception:
        # No provider data/error is logged and no partial provider mutation merged.
        chosen=review=None
    return apply_result(factory,identifier,marker,index,chosen,review)
