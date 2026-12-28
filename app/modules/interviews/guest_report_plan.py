"""Presentation-only slots and planned criteria. Missing answers are not zeroes."""
from html import escape
from . import guest

def planned_check_labels(question):
    return [str(c.get("label")) for c in (question.get("checks") or []) if isinstance(c,dict) and c.get("label")]

def planned_question(question,index):
    return str(question.get("text") or f"Planned question {index} - generated during the interview.")

def plan_status(row,score):
    if row is None:return "Not answered"
    if row.get("skipped"):return "Skipped"
    if score is not None:return "Assessed"
    if row.get("review_until") or row.get("review_job_until"):return "Review pending"
    if row.get("text"):return "Saved, no numerical score"
    return "Not captured"

def completion_points(state,points,*,public_preview=False):
    """Fill display slots only. Never change the persisted state or score."""
    questions=state.get("questions") or []
    answers=state.get("answers") or []
    out=[]
    for index,q in enumerate(questions,1):
        q=q or {}
        p=dict(points[index-1]) if index<=len(points) else {
            "q":index,"score":None,"matched":0,"criteria":0,"total":0,
            "pace":None,"seconds":None,"fillers":None,"tokens":[],
            "lighting":None,"words":None,"skipped":False}
        row=answers[index-1] if index<=len(answers) else None
        adaptive=q.get("parent_index") is not None or q.get("source") in ("adaptive","follow-up") or q.get("kind")=="follow-up"
        prompt=("Adaptive follow-up - exact question available in the owned Full Report." if public_preview and adaptive else planned_question(q,index))
        labels=(["Follow-up reasoning"] if public_preview and adaptive else planned_check_labels(q))
        p.update(q=index,planned=row is None,prompt=prompt,planned_labels=labels)
        if row is None or not p.get("status"):p["status"]=plan_status(row,p.get("score"))
        out.append(p)
    return out

def plan_rows(state):
    answers=list(state.get("answers") or [])
    total=len(state.get("questions") or [])
    return answers+[{"planned":True,"text":"","capture":"none"} for _ in range(max(0,total-len(answers)))]

def planned_evidence(state,fix=False,limit=3):
    """Neutral assessment-plan cards, not personalized feedback or missing checks."""
    out=[]
    for i,q in enumerate(state.get("questions") or [],1):
        labs=planned_check_labels(q)
        criteria=", ".join(labs) or "Follow-up reasoning and explanation"
        adaptive=q.get("parent_index") is not None or q.get("source") in ("adaptive","follow-up") or q.get("kind")=="follow-up"
        if adaptive:criteria="Follow-up reasoning and explanation"
        msg=(str(q.get("guidance") or ("Practice "+criteria+". Explain how you would demonstrate or verify it.")) if fix and not adaptive else ("Explain your reasoning using the follow-up context." if fix else criteria))
        out.append((i, "Practice guidance" if fix else "Planned criteria", msg))
        if len(out)>=limit:break
    return out

def score_plan_cards(points):
    rows=[]
    for p in points:
        q=p["q"];v=p["score"]
        status=p["status"];score=f"{v} / 100" if v is not None else "Not assessed"
        if p.get("planned"):note="No answer submitted for this question."
        elif status=="Skipped":note="This turn was skipped or timed out."
        else:note="Saved reference result." if v is not None else "No numerical reference score is available."
        labels=", ".join(p.get("planned_labels",[])) or "No fixed numerical criteria for this question."
        rows.append(f'<article class="ic-plan-card rounded-xl bg-canvas border border-border-hairline p-4 flex flex-col gap-3"><div class="ic-plan-card-top"><strong class="font-mono text-cobalt">Q{q}</strong><span class="ic-plan-status">{escape(status)}</span></div><h3 class="font-heading text-body-md text-ink">{escape(p["prompt"])}</h3><p class="text-body-sm text-ink-muted"><strong>Planned criteria:</strong> {escape(labels)}</p><div class="ic-plan-card-metrics"><div><span>Reference coverage</span><strong>{escape(score)}</strong></div><div><span>Capture time</span><strong>{escape(str(p["seconds"])+"s" if p.get("seconds") is not None else "Not measured")}</strong></div></div><p class="text-body-sm text-ink-muted">{escape(note)}</p><button type="button" class="ic-plan-inspect" data-question="{q}" data-plan-inspect>Inspect Q{q}</button></article>')
    return "".join(rows) or '<p>No question plan available for this interview.</p>'
