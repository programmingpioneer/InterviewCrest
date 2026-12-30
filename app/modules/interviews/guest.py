"""Guest ownership, turn persistence and transfer into account history."""
from datetime import datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
import json
import re
import secrets

from fastapi import HTTPException
from sqlalchemy import delete, select, update, or_

from app.db.models import GuestInterview, InterviewSession, InterviewTurn, utcnow
from app.modules.auth.service import resolve_session
from app.modules.evaluation.reference import detect

COOKIE = "ic_guest"
GUEST_HOURS = 24
TURN_COUNT = 3
MAX_TURN_COUNT = 14


def guest_token(request):
    value = request.cookies.get(COOKIE, "")
    return value if re.fullmatch(r"[A-Za-z0-9_-]{43}", value) else ""


def ensure_cookie(request, response):
    response.set_cookie(COOKIE, guest_token(request) or secrets.token_urlsafe(32), max_age=GUEST_HOURS*3600,
                        httponly=True, secure=True, samesite="strict", path="/")


def digest(token):
    return sha256(token.encode()).hexdigest()


def user_for(db, request):
    return resolve_session(db, request.cookies.get("ic_session", ""))


def owned(db, request, identifier):
    item = db.get(GuestInterview, identifier)
    if item and item.claimed_session_id is not None:
        session = db.get(InterviewSession, item.claimed_session_id)
        user = user_for(db, request)
        if user and session and session.user_id == user.id:
            return item
    elif item and guest_token(request) and item.expires_at > utcnow():
        if compare_digest(item.owner_digest, digest(guest_token(request))):
            return item
    raise HTTPException(404, "Practice session unavailable. Unclaimed sessions expire after 24 hours.")


def purge_expired(db, now, limit=None):
    """Purge only expired unclaimed sessions; periodic work uses a bounded batch."""
    criteria = (GuestInterview.claimed_session_id.is_(None), GuestInterview.expires_at <= now)
    if limit is not None:
        ids = list(db.scalars(select(GuestInterview.id).where(*criteria)
                              .order_by(GuestInterview.expires_at, GuestInterview.id).limit(limit)))
        if not ids:
            return 0
        criteria += (GuestInterview.id.in_(ids),)
    return db.execute(delete(GuestInterview).where(*criteria)).rowcount


def pending(item):
    # Older deployments occasionally lost pending_until before cleaning the row.
    return pending_count(state_of(item)) > 0


def state_of(item):
    return json.loads(item.state)


def encoded(state):
    return json.dumps(state, ensure_ascii=False, separators=(",", ":"))


def save_state(db, item, state, pending_until=None):
    result = db.execute(update(GuestInterview).where(
        GuestInterview.id == item.id, GuestInterview.revision == item.revision,
        GuestInterview.claimed_session_id.is_(None), GuestInterview.expires_at > utcnow(),
    ).values(revision=GuestInterview.revision+1, state=encoded(state), pending_until=pending_until)
      .execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "The session changed. Refresh to load your saved answer.")
    db.commit()


def discard_empty(db, item):
    """Remove only an owned, unfinished guest attempt without a saved answer.

    Revision comparison prevents cancelling a session whose answer or claim
    committed concurrently.
    """
    state = state_of(item)
    if item.claimed_session_id is not None or state["finished"] or spoken_count(state):
        raise HTTPException(409, "This interview cannot be discarded.")
    result = db.execute(delete(GuestInterview).where(
        GuestInterview.id == item.id, GuestInterview.revision == item.revision,
        GuestInterview.claimed_session_id.is_(None), GuestInterview.expires_at > utcnow(),
        GuestInterview.owner_digest == item.owner_digest,
    ).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "The session changed. Refresh to load your saved answer.")
    db.commit()
    return {"finished": True, "cancelled": True, "spoken_count": 0, "url": "/guest/setup"}


REVIEW_KEYS = ("review_until", "review_job_until", "review_attempts")


def parse_review_time(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo is None else None
    except (TypeError, ValueError, OverflowError):
        return None


def has_review_job(row):
    return any(key in row for key in REVIEW_KEYS)


def review_job_deadline(row):
    # Legacy lease-only rows may still finish within their original lease,
    # but must never acquire an unbounded retry window.
    return parse_review_time(row.get("review_job_until", row.get("review_until")))


def review_attempts(row):
    attempts = row.get("review_attempts", 0)
    return attempts if type(attempts) is int and attempts >= 0 else None


def finish_review(row, status):
    for key in REVIEW_KEYS:
        row.pop(key, None)
    row["review_status"] = status


def review_deadline(state):
    # Retain expired markers in the DB index until recovery actually cleans
    # them. The UI uses pending_count, which excludes elapsed deadlines.
    deadlines = [review_job_deadline(row) or utcnow() for row in state["answers"] if has_review_job(row)]
    return max(deadlines, default=None)


def pending_count(state):
    now = utcnow()
    return sum(bool(parse_review_time(row.get("review_until")) and
                    (deadline := review_job_deadline(row)) and deadline > now)
               for row in state["answers"] if has_review_job(row))


def answer_review_status(row, now=None):
    """Classify persisted review work without treating fallback as AI success."""
    if row.get("skipped") or not row.get("text"):
        return "not_answered"
    if has_review_job(row):
        deadline = review_job_deadline(row)
        if parse_review_time(row.get("review_until")) and deadline and deadline > (now or utcnow()):
            return "pending"
        return "fallback"
    if row.get("review_status") == "complete" or row.get("review_source") == "llm":
        return "complete"
    if row.get("review_status") in ("fallback", "queued", "running", "retry"):
        return "fallback"
    return "reference_only"


def report_review_progress(state):
    """Counts describe saved spoken answers, not the number of planned slots."""
    counts = dict(pending=0, complete=0, fallback=0, reference_only=0)
    now = utcnow()
    for row in state["answers"]:
        status = answer_review_status(row, now)
        if status in counts:
            counts[status] += 1
    total = sum(counts.values())
    status = ("pending" if counts["pending"] else "partial" if counts["fallback"]
              else "ready" if counts["complete"] else "reference_only")
    return {"total": total, **counts, "resolved": total-counts["pending"], "status": status}


def save_review_state(db, item, state):
    """CAS against the current revision; never hold this session during inference."""
    changed = db.execute(update(GuestInterview).where(
        GuestInterview.id == item.id, GuestInterview.revision == item.revision,
        or_(GuestInterview.claimed_session_id.is_not(None), GuestInterview.expires_at > utcnow()),
    ).values(revision=GuestInterview.revision+1, state=encoded(state),
             pending_until=review_deadline(state)).execution_options(synchronize_session=False))
    if changed.rowcount == 1:
        db.commit()
        return True
    db.rollback()
    return False


def merge_review(factory, identifier, index, marker, review, suggestion=None):
    """Merge only a current, unexpired result; preserve deterministic scoring."""
    for _ in range(5):
        with factory() as db:
            item = db.get(GuestInterview, identifier)
            if not item or (item.claimed_session_id is None and item.expires_at <= utcnow()):
                return False
            state = state_of(item)
            if not 0 <= index < len(state["answers"]):
                return False
            row = state["answers"][index]
            lease, deadline = parse_review_time(marker), review_job_deadline(row)
            now = utcnow()
            if (row.get("review_until") != marker or row.get("review_status") == "retry"
                    or not lease or not deadline or lease <= now or deadline <= now):
                return False
            protected = row.get("review_source") == "reference" or state.get("extended_scoring") or bool(state.get("custom_role"))
            for field in ("coverage", "review_source", "improvement", "clarity", "model_evidence", "ai_reference_feedback"):
                if field not in review:
                    continue
                if protected and field in ("coverage", "review_source"):
                    continue
                if state.get("extended_scoring") and field == "improvement":
                    continue
                row[field] = review[field]
            finish_review(row, "complete")
            target=index+2
            if suggestion and state.get("custom_role"):
                target=next((i for i in range(max(index+2,int(state.get("served_up_to",-1))+1),len(state["questions"]))
                    if state["questions"][i].get("kind")=="follow-up" and not any(
                        state["questions"][i].get(k) for k in ("reference_rule","extended_rule","probe_rubrics"))),
                    len(state["questions"]))
            if suggestion and timed(state) and (not state.get("custom_role") and state.get("duration_seconds")!=900 and not state.get("adaptive_quick") or bool(state.get("custom_role"))) and not state["finished"] and len(state["answers"])<target<len(state["questions"]) and int(state.get("served_up_to",-1))<target and state["questions"][target].get("kind")=="follow-up" and not any(state["questions"][target].get(k) for k in ("reference_rule","extended_rule","probe_rubrics")):
                if state.get("plan_version") in ("custom-coaching-v2","cloud-custom-v1") and state["questions"][target].get("kind")!="follow-up":
                    # Keep the prebuilt number of core questions and closing turns stable.
                    suggestion=None
                words=set(re.findall(r"\w+",suggestion["text"].casefold())) if suggestion else set()
                if suggestion and all(len(words & set(re.findall(r"\w+",q["text"].casefold())))/max(1,len(words | set(re.findall(r"\w+",q["text"].casefold()))))<.7 for q in state["questions"]):
                    if state.get("custom_role"):
                        suggestion={**suggestion,"kind":"follow-up","source":"adaptive","guidance":"Explain your action, reasoning and how you verified the result. AI-generated follow-up, uncalibrated."}
                    state["questions"][target]=suggestion
            if save_review_state(db, item, state):
                return True
    return False


def fail_review(factory, identifier, index, marker, max_attempts):
    """Release failed work now, with a bounded backoff; never merge a partial result."""
    for _ in range(5):
        with factory() as db:
            item = db.get(GuestInterview, identifier)
            if not item or (item.claimed_session_id is None and item.expires_at <= utcnow()):
                return False
            state = state_of(item)
            if not 0 <= index < len(state["answers"]):
                return False
            row = state["answers"][index]
            if row.get("review_until") != marker or row.get("review_status") == "retry":
                return False
            now = utcnow()
            deadline = review_job_deadline(row)
            attempts = review_attempts(row)
            if not deadline or deadline <= now or attempts is None or attempts >= max_attempts or not row.get("review_job_until"):
                finish_review(row, "fallback")
            else:
                row["review_until"] = min(now + timedelta(seconds=5*max(1, attempts)), deadline).isoformat()
                row["review_status"] = "retry"
            if save_review_state(db, item, state):
                return True
    return False


def interviewer_lead_in(state,index):
    """Short neutral conversation cues separate from the scored prompt."""
    questions=state.get("questions",[])
    if not 0<=index<len(questions):return ""
    from .dialogue import VERSION as DIALOGUE_VERSION, opening, KNOWN_CUES
    modern=state.get("dialogue_version")==DIALOGUE_VERSION
    if index==0:
        return opening(state.get("level")) if modern else "Hi, I'm Alex, your AI practice interviewer. Let's get started."
    question=questions[index]
    if question.get("kind")=="follow-up":
        if question.get("probe_basis")=="no captured substantive answer" or question.get("text","").startswith("Let's approach that from another angle."):
            return ""
        if modern and question.get("dialogue_cue") in KNOWN_CUES:return question["dialogue_cue"]
        strong=question.get("probe_basis") in {"demonstrated reference points","reasoning or verification cue"}
        options=("Let's build on that.","Let's go a little deeper.","Now let's apply that reasoning.") if strong else (
            "Let's look at one detail.","Let's make that more concrete.","I'd like to explore that part a little further.")
        return options[(index//2)%len(options)]
    if question.get("kind")=="closing":return ""
    if modern and question.get("dialogue_cue") in KNOWN_CUES:return question["dialogue_cue"]
    if state.get("adaptive_quick") and index in {2,4}:return "Let's move to another question."
    if index in {4,8}:return "Let's move to another question."
    return ""


def stable_voice_slot(state,index):
    """Only prepared slots that answer contextualization cannot change."""
    questions=state.get("questions",[])
    return (0<=index<len(questions) and questions[index].get("kind") in ("core","closing")
            and (bool(state.get("custom_role")) or state.get("adaptive_quick")
                 or state.get("duration_seconds")==900))


def turn_count(state):
    return len(state.get("questions") or [None]*TURN_COUNT)


def turn_budget_seconds(state,index):
    total=turn_count(state)
    if not 0<=index<total:return 0
    base,remainder=divmod(state.get("duration_seconds") or 0,total)
    return base+(1 if index<remainder else 0)


def timed(state):
    return state.get("duration_seconds") in (60,300,900)

ANSWER_WAIT_SECONDS = 120


def speech_clock(state):
    return state.get("answer_clock") == "speech"


def open_clock(state):
    if timed(state) and not state.get("started_at"):
        now=utcnow()
        state["started_at"]=now.isoformat()
        cap=state["duration_seconds"]+(ANSWER_WAIT_SECONDS*turn_count(state) if speech_clock(state) else 0)
        state["call_deadline"]=(now+timedelta(seconds=cap)).isoformat()
        set_turn_clock(state,now)


def set_turn_clock(state,now=None):
    now=now or utcnow()
    if not timed(state) or not state.get("call_deadline"):return
    if speech_clock(state):
        state.pop("turn_started_at",None)
        state.pop("turn_deadline",None)
        state["answer_wait_deadline"]=min(datetime.fromisoformat(state["call_deadline"]),now+timedelta(seconds=ANSWER_WAIT_SECONDS)).isoformat()
    else:
        state.pop("turn_deadline",None)
        start_answer_clock(state,now)


def start_answer_clock(state,now=None):
    if state.get("turn_deadline"):return
    now=now or utcnow()
    state["turn_started_at"]=now.isoformat()
    state["turn_deadline"]=min(datetime.fromisoformat(state["call_deadline"]),now+timedelta(seconds=turn_budget_seconds(state,len(state["answers"])))).isoformat()
    state.pop("answer_wait_deadline",None)


def timer_status(state):
    remaining=clock_remaining(state,"turn_deadline")
    call=clock_remaining(state,"call_deadline")
    waiting=clock_remaining(state,"answer_wait_deadline")
    index=len(state["answers"])
    budget=turn_budget_seconds(state,index)*1000
    if state.get("finished"):
        return {"call_remaining_ms":0,"turn_remaining_ms":0,"turn_budget_ms":0,
                "turn_clock_running":False,"answer_wait_remaining_ms":None}
    if speech_clock(state) and timed(state):
        remaining=budget if remaining is None else min(budget,remaining)
        call=sum(turn_budget_seconds(state,i)*1000 for i in range(index+1,turn_count(state)))+remaining
    return {"call_remaining_ms":call,"turn_remaining_ms":remaining,"turn_budget_ms":budget,
            "turn_clock_running":bool(state.get("turn_deadline")),
            "answer_wait_remaining_ms":waiting}


def clock_remaining(state,key):
    if not state.get(key):return None
    return max(0,int((datetime.fromisoformat(state[key])-utcnow()).total_seconds()*1000))

def skipped_answer(question=None):
    row={"text":"","coverage":None,"review_source":None,"duration":None,"lighting":None,
         "improvement":"","clarity":None,"skipped":True,"capture":"none"}
    if question and question.get("kind") in ("core","follow-up"):
        from types import SimpleNamespace
        reviewed=make_answer(question,SimpleNamespace(text="",duration_ms=None,lighting=None,capture=None))
        row.update(coverage=reviewed["coverage"],review_source=reviewed["review_source"],
                   improvement=reviewed["improvement"])
    return row

def spoken_count(state):
    return sum(not row.get("skipped") for row in state["answers"])

def contextualize_next(state,index):
    if index>=len(state["questions"]) or index<=0:return
    previous=state["answers"][index-1]
    if state.get("custom_role"):
        slot=state["questions"][index]
        if state.get("plan_version") in ("custom-coaching-v2","cloud-custom-v1") and slot.get("probe_partial") and slot.get("probe_strong"):
            from .full_interview import prepare_followup
            prepare_followup(state,index)
        return
    if state.get("duration_seconds")==900 or state.get("adaptive_quick"):
        from app.modules.interviews.full_interview import prepare_followup
        prepare_followup(state,index)
        return
    if state.get("article") and state["questions"][index].get("extended_rule"):return
    if state["questions"][index]["source"]!="reference" or previous.get("skipped"):return
    if state["questions"][index].get("reference_rule"):
        # Immediate curated transition; never splice a candidate transcript into
        # the next question. Async adaptive review can replace only a future turn.
        prior=state["questions"][index-1].get("reference_rule")
        current=state["questions"][index]
        if prior=="count-semantics" and current["reference_rule"]=="candidate-left-join":
            matched=(previous.get("coverage") or {}).get("matched",0)
            if matched==0:
                prefix="Let's try another SQL scenario. "
                if not current["text"].startswith(prefix):current["text"]=prefix+current["text"]
            elif matched<3:
                current["text"]="Consider a candidate with no interviews. How would your SQL count sessions without losing that candidate?"
            else:
                current["text"]="Apply those counting rules after a join. How would you count interviews per candidate, including candidates with none?"
        elif prior=="candidate-left-join" and current["reference_rule"]=="missing-scores":
            current["text"]="A join can leave data missing. Given scores of 0, 80 and missing, how would you handle incomplete rows before reporting their mean?"
        elif prior=="seat-invariant" and current["reference_rule"]=="inclusive-boundary":
            if (previous.get("coverage") or {}).get("matched",0)>=2:
                current["text"]="Apply that idea to input testing. A scholarship requires at least 80. Which boundary test catches an accidental greater-than comparison, and what should it assert?"
            else:
                current["text"]="Let's try a boundary case. A scholarship accepts scores of at least 80. Which test catches an accidental greater-than comparison, and what should the expected outcome be?"
        elif prior=="inclusive-boundary" and current["reference_rule"]=="git-regression":
            current["text"]="Suppose your test passed last week but fails today. How would you find the first commit that caused the regression?"
        return

    # Never interpolate arbitrary answer evidence into a future spoken question.
    from .dialogue import safe_cue
    cue=safe_cue(state["questions"][index-1],previous)
    if cue:state["questions"][index]["dialogue_cue"]=cue


def make_answer(question, answer):
    spell = answer.text.strip()
    coverage = None
    improvement = ""
    if question.get("extended_rule"):
        from app.modules.evaluation.extended_reference import evaluate_question, reference_tip
        coverage=evaluate_question(question,spell)
        improvement=reference_tip(question,coverage) if coverage else "Reference assessment unavailable."
    elif question["source"] == "reference":
        if question.get("reference_rule"):
            from app.modules.evaluation import software_engineer_reference as software, web_developer_reference as web
            if question["reference_rule"] in web.CHECKERS:
                coverage = web.detect_web_developer(spell, question)
                improvement = web.reference_tip(question,coverage)
            elif question["reference_rule"] in software.CHECKERS:
                coverage = software.detect_software_engineer(spell, question)
                improvement = software.reference_tip(question,coverage)
            else:
                from app.modules.evaluation.data_analyst_reference import detect_data_analyst, reference_tip
                coverage = detect_data_analyst(spell, question)
                improvement = reference_tip(question,coverage)
        else:
            from app.modules.evaluation.reference import RUBRIC
            coverage = detect(spell, question["text"], question)
            coverage["rubric_version"]=RUBRIC
    elif question["source"] in {"practice","follow-up","closing"}:
        improvement=question.get("guidance","Review your answer and give one specific example.")
    from app.modules.evaluation.full_coaching import build_coaching
    coaching=build_coaching(question,spell,coverage)
    return {
        **({"coaching":coaching} if coaching is not None else {}),
        "text": spell, "coverage": coverage, "review_source": "reference" if coverage else None,
        "duration": answer.duration_ms, "lighting": answer.lighting, "capture": getattr(answer,"capture",None),
        **({"camera_motion": answer.camera_motion} if getattr(answer,"capture",None)=="voice" and getattr(answer,"camera_motion",None) in ("steady","movement") else {}),
        "improvement": improvement, "clarity": None,
    }


def assessment_slots(state):
    if state.get("custom_role"):return 0
    if state.get("extended_scoring"):
        return 6 if state.get("adaptive_quick") else 12
    # A quick interview may end early or skip. Its denominator is the actual
    # planned reference questions, not the number of spoken answers.
    rows=state.get("answers",[])
    return sum(q.get("source")=="reference" or bool(q.get("extended_rule")) or
               (i<len(rows) and rows[i].get("coverage") is not None)
               for i,q in enumerate(state.get("questions",[])))


def score_for(state):
    if state.get("custom_role"):return {"value":None,"reviewed":0,"label":"Uncalibrated role coaching"}
    rows = [row for row in state["answers"] if row["coverage"] is not None]
    totals = sum(row["coverage"]["total"] for row in rows)
    matched = sum(row["coverage"]["matched"] for row in rows)
    sources = {row["review_source"] for row in rows}
    label = "AI rubric coverage" if sources == {"llm"} else "Reference coverage" if sources == {"reference"} else "Combined rubric coverage"
    unscored_adaptive = any(q.get("source")=="adaptive" and row.get("coverage") is None
                            for q,row in zip(state.get("questions",[]),state["answers"]))
    if (len(rows)<assessment_slots(state) and sources <= {"reference"}) or (unscored_adaptive and sources <= {"reference"}):
        label="Partial reference coverage"
    return {"value": round(100*matched/totals) if totals else None, "reviewed": len(rows), "label": label}


def claim(db, item, state, user):
    if item.claimed_session_id is not None:
        return item.claimed_session_id
    saved = InterviewSession(
        user_id=user.id, category_id=item.category_id, status="completed",
        level=state["level"], language="en", created_at=item.created_at,
        practice_plan=encoded({"practice": "role", "role": state["role"], "guest_report": item.id, "duration_seconds":state.get("duration_seconds"), "question_count":turn_count(state)}),
    )
    db.add(saved)
    db.flush()
    for index, answer in enumerate(state["answers"]):
        db.add(InterviewTurn(session_id=saved.id, sequence=index*2, speaker="ai", content=state["questions"][index]["text"]))
        if not answer.get("skipped"):
            db.add(InterviewTurn(session_id=saved.id, sequence=index*2+1, speaker="candidate", content=answer["text"]))
    changed = db.execute(update(GuestInterview).where(
        GuestInterview.id == item.id, GuestInterview.revision == item.revision,
        GuestInterview.claimed_session_id.is_(None), GuestInterview.expires_at > utcnow(),
    ).values(claimed_session_id=saved.id, revision=GuestInterview.revision+1)
      .execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "The session changed. Refresh to load your report.")
    db.commit()
    return saved.id
