"""Private prepared-plan metadata and deterministic role/focus selection."""
from .guest_focus_tracks import FOCUS_TRACKS, focus_description

VERSION="interview-blueprint-v1"
COUNTS={60:3,300:6,900:14}

# Move entire reference core/probe blocks rather than change rubrics or wording.
# Each rotation gives a different entry point without presenting a narrower
# calibrated score than the existing complete reference assessment supports.
START_BLOCK={
    "data-quality":2,"data-modeling":1,"statistics":1,
    "frontend-ui":0,"frontend-debug":1,"software-testing":1,
    "backend-api":1,"finance-case":1,"civil-case":1,"product-research":2,
    "sales-case":1,"support-case":1,"clinical-knowledge":0,"patient-communication":1,
    "medical-ethics":2,"clinical-case":1,"stakeholder":1,"leadership":2,
}

def reorder_plan(questions, track):
    if not track:return questions
    if track.startswith("article-"):
        offset=1 if track.endswith("-evidence") else 2 if track.endswith("-scenario") else 0
    else:
        offset=START_BLOCK.get(track,0)
    if not offset:return questions
    if len(questions)==3:
        return questions[offset:]+questions[:offset]
    if len(questions) not in (6,14) or any(
            questions[i].get("kind")!="core" or questions[i+1].get("kind")!="follow-up"
            for i in range(0,6,2)):
        return questions
    blocks=[questions[i:i+2] for i in range(0,6,2)]
    result=[]
    for core,probe in blocks[offset:]+blocks[:offset]:
        probe["parent_index"]=len(result)
        result.extend((core,probe))
    return result+questions[6:]

def prepared_blueprint(state,source):
    """Questions and their actual criteria live in state.questions, not public metadata."""
    questions=state["questions"]
    count=COUNTS[state["duration_seconds"]]
    if len(questions)!=count or any(not isinstance(q.get("text"),str) or not q["text"].strip()
            or not isinstance(q.get("checks"),list) for q in questions):
        raise ValueError("Prepared interview plan incomplete")
    for q in questions:
        if not q.get("guidance") and not q.get("checks") and not q.get("extended_rule"):
            q["guidance"]="Describe a concrete action, explain your reasoning and verify the outcome."
    return {"version":VERSION,"status":"ready","source":source,"question_count":count,
            "instructions":{"role":state["role"],"experience":state["level"],
                "focus":focus_description(state,state["focus"]),"focus_family":state["focus"],
                "article":state["article"],"context":state.get("interview_context",""),
                "duration_seconds":state["duration_seconds"],
                "approach":"Role-specific practice; ask one question at a time; ground follow-ups in saved answers; no confidential data.",
                "evaluation":"Qualitative coaching, no calibrated competency score." if state.get("custom_role") else "Preserve the frozen reference criteria and evidence-based feedback."},
            "followup_policy":"Use prepared probes before optional answer-grounded model suggestions; never wait for model inference during a turn."}

def preparation_receipt(state):
    bp=state.get("interview_blueprint")
    if bp:
        return {key:bp[key] for key in ("status","source","question_count")}
    return {"status":"ready","source":"existing-plan","question_count":len(state.get("questions",[]))}


async def choose_prepared_opening(agents,instructions,openings):
    """One bounded, tool-free selection. Any invalid/unavailable result falls back."""
    import asyncio
    from app.integrations.guest_agents import PreparedOpeningChoice
    from app.integrations.ai_provider import InvalidProviderOutput
    try:
        async with asyncio.timeout(2.5):
            result=await agents.run("prepare",{"instructions":instructions,"openings":list(openings)},PreparedOpeningChoice)
        return result.opening_index if isinstance(result,PreparedOpeningChoice) else None
    except Exception:
        # Optional local preparation is never allowed to block a reference-ready plan.
        # CancelledError is not swallowed (it derives from BaseException).
        return None
