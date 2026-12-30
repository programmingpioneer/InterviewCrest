"""Stitch report presentation. All observations come from saved answer evidence.
No emotional, biometric, competency, or hiring inference is produced here."""
from html import escape
import re
import json
from datetime import datetime

from . import guest
from .guest_content import ARTICLES
from .guest_report_plan import completion_points, plan_rows, planned_evidence
from .guest_practice_plan import practice_drills

FILLER = re.compile(r"\b(?:um+|uh+|erm+|hmm+)\b", re.I)
WORDS = re.compile(r"\b[\w'-]+\b")
UNAVAILABLE = "Not measured"
LIGHT = {"dim": "Dim lighting", "moderate": "Moderate lighting", "bright": "Bright lighting"}
LIGHT_HELP = {"dim": "Try soft front lighting.", "moderate": "Maintain even lighting.", "bright": "Reduce glare or direct light."}
def e(value):
    return escape(str(value), quote=True)
def seconds(ms):
    return f"{round(ms/1000,1):g}s" if ms else UNAVAILABLE
def observation_data(state):
    points=[]; captured_ms=words_timed=0; voice_count=fillers=0; lights={k:0 for k in LIGHT}; motions={"steady":0,"movement":0}
    for i,row in enumerate(state.get("answers",[])):
        voice=row.get("capture")=="voice" and not row.get("skipped")
        text=row.get("text","") or ""
        duration=row.get("duration") if voice else None
        tokens=FILLER.findall(text) if voice else []
        count=len(WORDS.findall(text)) if voice else 0
        pace=round(60000*count/duration) if duration and duration>=1000 and count else None
        if voice:voice_count+=1;fillers+=len(tokens)
        if duration:captured_ms+=duration;words_timed+=count
        light=row.get("lighting") if not row.get("skipped") else None
        if light in lights:lights[light]+=1
        motion=row.get("camera_motion") if voice else None
        if motion in motions:motions[motion]+=1
        coverage=row.get("coverage") or {}
        total=coverage.get("total",0);matched=coverage.get("matched",0)
        points.append({"q":i+1,"seconds":round(duration/1000,1) if duration else None,
                       "pace":pace,"fillers":len(tokens) if voice else None,"tokens":tokens,
                       "lighting":light if light in lights else None,"motion":motion if motion in motions else None,"words":count if voice else None,
                       "score":round(100*matched/total) if total else None,"matched":matched,"total":total,
                       "skipped":bool(row.get("skipped"))})
    return {"points":points,"captured_ms":captured_ms,"voice_count":voice_count,
            "pace":round(words_timed*60000/captured_ms) if captured_ms and words_timed else None,
            "fillers":fillers if voice_count else None,"lights":lights,"motions":motions}
def icon(name,color="text-cobalt",size="text-lg"):
    return f'<span class="material-symbols-outlined {size} {color}" aria-hidden="true">{e(name)}</span>'
def badge(text,color="teal"):
    return f'<span class="ic-report-badge px-3 py-1 rounded-full bg-{color}-soft text-{color} font-mono text-mono-sm font-semibold">{e(text)}</span>'
def glyph(name,color="cobalt",big=False):
    return f'<span class="{"w-11 h-11 rounded-xl" if big else "w-9 h-9 rounded-lg"} bg-{color}-soft text-{color} flex items-center justify-center shrink-0">{icon(name,"", "text-2xl" if big else "text-lg")}</span>'
def header(title,copy,symbol="monitoring",right="",color="cobalt",h="h2"):
    return f'<div class="ic-report-section-header flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-border-hairline"><div class="flex items-start gap-3.5 min-w-0">{glyph(symbol,color,True)}<div class="min-w-0"><{h} class="font-heading text-h3 text-ink">{e(title)}</{h}><p class="font-body text-body-sm text-ink-muted">{e(copy)}</p></div></div><div class="flex flex-wrap items-center gap-2.5">{right}</div></div>'
def jump(key,text,question=None):
    return f'<button type="button" data-jump-tab="{e(key)}"{f' data-jump-question="{question}"' if question is not None else ""} class="jump-tab-btn inline-flex items-center gap-1 text-cobalt font-body text-label-sm hover:underline">{e(text)} {icon("arrow_forward","text-cobalt","text-sm")}</button>'
def link(url,text,primary=False):
    classes="bg-cobalt text-surface-white hover:bg-cobalt-dark" if primary else "bg-canvas border border-border-hairline text-cobalt hover:border-cobalt"
    return f'<a href="{e(url)}" class="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full font-body text-label-md {classes}">{e(text)} {icon("arrow_forward","", "text-sm")}</a>'
def meter(value,label):
    if value is None:return '<div class="ic-report-meter-empty" aria-hidden="true"></div>'
    return f'<progress class="ic-report-meter" max="100" value="{max(0,min(100,value))}" aria-label="{e(label)}"></progress>'
def metric(name,value,note,symbol,color="cobalt",progress=None,standalone=False):
    base="rounded-xl bg-surface-white border border-border-hairline p-5" if standalone else "p-4 rounded-xl bg-canvas border border-border-hairline"
    return f'<div class="{base} ic-report-metric flex flex-col justify-between gap-3 min-w-0"><div class="flex items-center justify-between gap-2"><span class="font-body text-label-sm text-ink-muted">{e(name)}</span>{glyph(symbol,color)}</div><span class="ic-report-value font-mono text-xl font-bold text-ink tabular-nums">{e(value)}</span>{meter(progress,name) if progress is not None else ""}<p class="font-body text-body-sm text-ink-muted">{e(note)}</p></div>'
def strip(items):
    return "".join(f'<div class="px-4 flex items-center gap-3 min-w-0">{icon(sym,"text-teal") }<div class="min-w-0"><span class="font-body text-label-sm text-ink-muted block">{e(name)}</span><span class="font-mono text-mono-sm font-semibold text-ink">{e(val)}</span></div></div>' for name,val,sym in items)
def list_rows(items,empty,fix=False,limit=8):
    if not items:return f'<p class="p-4 rounded-lg bg-canvas border border-border-hairline text-body-sm text-ink-muted">{e(empty)}</p>'
    color="cobalt" if fix else "teal"
    return "".join(f'<div class="p-3.5 rounded-lg bg-{color}-soft/45 border border-{color}/20"><span class="font-body text-label-sm text-{color} block mb-0.5">Q{q} &middot; {e(label)}</span><p class="font-body text-body-sm text-ink-muted">{e(note)}</p></div>' for q,label,note in items[:limit])
def chart_timing(points):
    valid=[p for p in points if p["seconds"] is not None]
    if not valid and not points:return '<div class="ic-report-empty-chart"><p>No captured answer timing available.</p></div>'
    maximum=max(5, max((p["seconds"] for p in valid),default=5))
    n=len(points);step=530/max(1,n);x=lambda i:48+step*(i+.5);y=lambda v:180-v/maximum*144
    parts=['<svg viewBox="0 0 640 220" class="w-full" role="img" aria-label="Captured answer duration by question">']
    for t in (0,.25,.5,.75,1):
        yy=y(maximum*t);parts.append(f'<line x1="44" x2="600" y1="{yy:.2f}" y2="{yy:.2f}" stroke="#d8dfec"/><text x="36" y="{yy+4:.2f}" text-anchor="end" class="ic-score-svg-label">{round(maximum*t,1):g}s</text>')
    for i,p in enumerate(points):
        xx=x(i);parts.append(f'<text x="{xx:.2f}" y="203" text-anchor="middle" class="ic-score-svg-label">Q{p["q"]}</text>')
        if p["seconds"] is None:
            parts.append(f'<text x="{xx:.2f}" y="165" text-anchor="middle" class="ic-score-svg-label">N/A</text>');continue
        yy=y(p["seconds"])
        if i and points[i-1]["seconds"] is not None:parts.append(f'<line x1="{x(i-1):.2f}" x2="{xx:.2f}" y1="{y(points[i-1]["seconds"]):.2f}" y2="{yy:.2f}" stroke="#1e40af" stroke-width="2.5"/>')
        parts.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="5" fill="#fff" stroke="#1e40af" stroke-width="2"><title>Q{p["q"]}: {p["seconds"]:g}s capture time</title></circle>')
    return "".join(parts)+"</svg>"
def chart_light(points):
    if not points:return '<div class="ic-report-empty-chart"><p>No camera lighting observations captured. Camera may have been off.</p></div>'
    rows=[]
    for p in points:
        color={"dim":"#7c8ba0","moderate":"#006a61","bright":"#1e40af"}.get(p["lighting"],"#d8dfec")
        rows.append(f'<div class="ic-light-cell"><span>Q{p["q"]}</span><span class="ic-light-dot" style="--light-color:{color}" aria-hidden="true"></span><strong>{e(LIGHT.get(p["lighting"],"Not captured"))}</strong></div>')
    return '<div class="ic-light-plot">'+"".join(rows)+'</div>'
def evidence_log(points,mode,compact=False):
    rows=[]
    for p in points:
        if mode=="camera":
            name=LIGHT.get(p["lighting"],"Not captured");note=LIGHT_HELP.get(p["lighting"],"No lighting observation saved for this question.")
            motion=p.get("motion")
            note+=" Recent scene: "+("steady." if motion=="steady" else "movement observed; check camera stability." if motion=="movement" else "not measured.")
        else:
            name=f'{p["seconds"]:g}s captured' if p["seconds"] is not None else "Timing unavailable"
            note=f'{p["fillers"]} captured filler token(s)' if p["fillers"] is not None else "No voice transcript measurement"
            if p["tokens"]:note+=": "+", ".join(p["tokens"][:5])
            note+= "." if compact else ". Pauses and response onset latency were not separately recorded."
        if p.get("planned"):name="Not answered";note="No answer or measurement was recorded for this planned question."
        rows.append(f'<div class="p-3.5 rounded-lg bg-canvas border border-border-hairline ic-report-evidence-row"><span class="font-mono text-mono-sm text-cobalt font-semibold">Q{p["q"]}</span><div><strong class="font-heading text-label-md text-ink">{e(name)}</strong><p class="font-body text-body-sm text-ink-muted">{e(note)}</p></div></div>')
    return "".join(rows) or '<p class="text-body-sm text-ink-muted">No submitted answers for this session.</p>'
def detail_question(index,row,question,p):
    total=p["total"];score=f'{p["score"]} / 100' if p["score"] is not None else "Not scored"
    text="No spoken answer captured before the time limit." if row.get("skipped") else row.get("text") or "No saved transcript."
    checks=(row.get("coverage") or {}).get("checks",[])
    check_html="".join(f'<li class="p-3 rounded-lg bg-canvas border border-border-hairline"><span class="font-heading text-label-md {"text-teal" if c.get("detected") else "text-cobalt"}">{e(c.get("label","Reference point"))}: {"Demonstrated" if c.get("detected") else "Not demonstrated"}</span>'+ (f'<p class="text-body-sm text-ink-muted"><q>{e(c["evidence"])}</q></p>' if c.get("evidence") else "")+'</li>' for c in checks)
    clarity=row.get("clarity") or {};coaching=row.get("coaching") or {}
    guidance=row.get("improvement") or coaching.get("next_step") or "Review the question and explain your reasoning, example and verification in your next practice."
    evidence="".join(f'<li>{e(v.get("label","Evidence"))}: <q>{e(v.get("evidence",""))}</q></li>' for v in row.get("model_evidence",[]))
    coach=f'<p><strong>Next practice:</strong> {e(guidance)}</p>'
    if clarity.get("feedback"):coach+=f'<p><strong>Clarity feedback:</strong> {e(clarity["feedback"])}</p>'
    if clarity.get("evidence"):coach+=f'<q>{e(clarity["evidence"])}</q>'
    if coaching.get("outline"):coach+=f'<p><strong>Practice outline:</strong> {e(coaching["outline"])}</p>'
    if evidence:coach+='<p>AI-identified transcript evidence:</p><ul>'+evidence+'</ul>'
    if coaching.get("observations"):coach+='<ul>'+''.join(f'<li>{e(v.get("label","Observation"))}: <q>{e(v.get("excerpt",""))}</q></li>' for v in coaching["observations"])+'</ul>'
    kind=question.get("kind","main").replace("-"," ").title()
    return f'<details class="ic-report-question rounded-xl bg-canvas border border-border-hairline" data-report-question name="ic-report-questions"><summary class="p-4 flex items-center gap-3"><span class="w-10 h-10 rounded-lg bg-cobalt-soft text-cobalt font-mono flex items-center justify-center shrink-0">Q{index}</span><div class="min-w-0 flex-1"><span class="text-label-sm text-ink-muted">{e(kind)}</span><h3 class="font-heading text-body-md text-ink">{e(question.get("text","Question"))}</h3></div>{badge(score,"teal" if total else "cobalt")}{icon("expand_more")}</summary><div class="p-4 flex flex-col gap-4 border-t border-border-hairline"><div class="flex gap-2" role="group" aria-label="Question answer views"><button type="button" data-answer-tab="transcript" aria-pressed="true" class="ic-answer-tab">Your transcript</button><button type="button" data-answer-tab="improve" aria-pressed="false" class="ic-answer-tab">Improve answer</button></div><div data-answer-panel="transcript" class="p-4 rounded-lg bg-surface-white border border-border-hairline"><p class="ic-report-transcript">{e(text)}</p><p class="text-body-sm text-ink-muted mt-2">{e(str(p["seconds"])+"s capture including pauses" if p["seconds"] is not None else "Timing unavailable")}</p></div><div data-answer-panel="improve" hidden class="p-4 rounded-lg bg-surface-white border border-border-hairline flex flex-col gap-3">{coach}</div><h4 class="font-heading text-label-md">Reference evidence</h4><ul class="flex flex-col gap-2">{check_html or "<li>No numerical reference criteria available.</li>"}</ul></div></details>'
def report_values(state,view,retry,identifier,meta):
    obs=observation_data(state);ps=completion_points(state,obs["points"]);rows=plan_rows(state);questions=state["questions"]
    spoken=guest.spoken_count(state);score=guest.score_for(state);value=score["value"];qcount=guest.turn_count(state)
    score_text=f"{value} / 100" if value is not None else "Not scored"
    score_label=score["label"] if value is not None or state.get("custom_role") else "Rubric coverage"
    historical=any(r.get("review_source")=="llm" for r in rows)
    rubric_word="Saved rubric" if historical else "Reference"
    pace=f'{obs["pace"]} wpm' if obs["pace"] is not None else UNAVAILABLE
    fillers=str(obs["fillers"]) if obs["fillers"] is not None else UNAVAILABLE
    captured=seconds(obs["captured_ms"]);nlights=sum(obs["lights"].values())
    light_count=f"{nlights} captured" if nlights else "Not captured"
    motion_count=sum(obs["motions"].values())
    motion_summary=f'{obs["motions"]["steady"]} steady / {obs["motions"]["movement"]} movement' if motion_count else UNAVAILABLE
    matched=sum(p["matched"] for p in ps);criteria=sum(p["total"] for p in ps)
    covered=[];missed=[]
    for i,row in enumerate(rows):
        if row.get("skipped"):continue
        for c in (row.get("coverage") or {}).get("checks",[]):
            target=covered if c.get("detected") else missed
            target.append((i+1,c.get("label","Reference point"),c.get("evidence") or ("Reference point demonstrated." if c.get("detected") else "Revisit this reference point in practice.")))
    assessed=score["reviewed"];slots=guest.assessment_slots(state)
    retry_url="/guest/setup?"+retry;answer_count=f"{spoken} / {qcount}"
    coached=sum(bool(r.get("coaching") or r.get("clarity")) for r in rows)
    met=[
      (score_label,score_text,"Matched saved rubric criteria, not a hiring score.","fact_check","teal",value),
      ("Reviewed",f"{assessed} / {slots}","Resolved reference assessment slots.","assignment_turned_in","cobalt",round(100*assessed/slots) if slots else None),
      ("Capture time",captured,"Includes recognition pauses.","schedule","cobalt",None),
      ("Filler words",fillers,"Literal filler tokens in voice transcript.","graphic_eq","teal",None)]
    tele=[("Questions answered",answer_count,"forum"),("Estimated capture pace",pace,"speed"),("Response latency",UNAVAILABLE,"timer"),("Lighting",light_count,"videocam")]
    stress_m=[("Response latency",UNAVAILABLE,"Prompt-to-speech latency was not stored.","timer","cobalt"),("Speaking pauses",UNAVAILABLE,"Separate pause events were not captured.","pause_circle","teal"),("Filler tokens",fillers,"Captured literal tokens only; not hesitation or stress.","graphic_eq","cobalt"),("Self-reported stress",UNAVAILABLE,"No self-report was collected. Fear or stress is not inferred.","monitor_heart","teal")]
    camera_m=[("Face visibility",UNAVAILABLE,"No face visibility measurement stored.","visibility","teal"),("Camera lighting",light_count,"Per-answer scene lighting only.","videocam","cobalt"),("Smiles & brows",UNAVAILABLE,"No expression recognition or emotion inference.","sentiment_satisfied","teal"),("Scene movement",motion_summary,"Recent raw-frame changes; not posture, gaze or facial motion.","crop_free","cobalt")]
    delivery_m=[("Estimated capture pace",pace,"Transcript words divided by capture duration including pauses.","speed","teal"),("Filler tokens",fillers,"Recognition can omit tokens.","graphic_eq","cobalt"),("Capture time",captured,"Actual recorded dictation time.","schedule","teal"),("Confidence",UNAVAILABLE,"Confidence is not inferred or scored.","record_voice_over","cobalt")]
    accuracy_m=[(score_label,score_text,"Question-specific saved rubric checks.","fact_check","teal"),("Demonstrated",f"{matched} / {criteria}" if criteria else "Not scored","Recorded matched criteria.","check_circle","cobalt"),("Assessed slots",f"{assessed} / {slots}","Actual assessment count.","assignment_turned_in","teal"),("Transcript coaching",str(coached),"Answers with saved coaching or clarity feedback.","auto_awesome","cobalt")]
    def metrics(items,standalone=False):return "".join(metric(*m,standalone=standalone) for m in items)
    # Select the most relevant measured turn across the entire interview,
    # not just the first three. No emotional state or quality rating is inferred.
    voice_points=sorted((p for p in ps if p.get("fillers") is not None and not p.get("planned") and not p.get("skipped")),key=lambda p:(-p["fillers"],p["q"]))
    camera_points=sorted((p for p in ps if not p.get("planned") and (p.get("lighting") is not None or p.get("motion") is not None)),key=lambda p:(-(p.get("lighting") in ("dim","bright")),-(p.get("motion")=="movement"),p["q"]))
    delivery_points=sorted(voice_points,key=lambda p:(not bool(rows[p["q"]-1].get("coaching") or rows[p["q"]-1].get("clarity")),-p["fillers"],p["q"]))
    voice_missing="No captured voice observations. Practise with the microphone enabled to collect transcript evidence."
    stress_action=(f'Q{voice_points[0]["q"]}: {voice_points[0]["fillers"]} filler token(s) captured. Try a deliberate pause instead of a filler word; this is not a stress measurement.' if voice_points and voice_points[0]["fillers"] else "No filler tokens were captured. Recognition may omit them; review your own delivery without inferring stress." if voice_points else voice_missing)
    if camera_points:
        cp=camera_points[0]; camera_action=f'Q{cp["q"]}: '+LIGHT_HELP.get(cp.get("lighting"),"Check even front lighting.")
        if cp.get("motion")=="movement":camera_action+=" Recent scene movement was observed; check camera stability."
    else:camera_action="No camera observations were captured. Check framing and lighting during your next device test."
    if delivery_points:
        dp=delivery_points[0];coaching=rows[dp["q"]-1].get("coaching") or {};delivery_action=f'Q{dp["q"]}: '+(coaching.get("next_step") or "Practise expressing the action, reason and expected result in your own words. Compare your capture pace only with your own attempts.")
    else:delivery_action=voice_missing
    accuracy_action=(f'Q{missed[0][0]}: Revisit {missed[0][1]}. Explain how you would demonstrate this reference point.' if missed else "All recorded reference points were demonstrated. Practise a concrete example and verification step." if criteria and matched==criteria else "No reference assessment is available yet. Submit an answer to collect evidence.")
    def agent(title,copy,symbol,data,summary,details,key,color="cobalt",next_practice=""):
        guidance=f'<div class="p-3.5 rounded-lg bg-canvas border border-border-hairline"><h3 class="font-heading text-label-md text-ink">Next practice</h3><p class="text-body-sm text-ink-muted">{e(next_practice)}</p></div>' if next_practice else ""

        return f'<section id="agent-{key}" class="col-span-6 rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col justify-between gap-5">{header(title,copy,symbol,badge(summary,color),color)}<div class="grid grid-cols-2 gap-3.5">{metrics(data)}</div><div class="p-4 rounded-xl bg-canvas border border-border-hairline flex flex-col gap-2.5"><h3 class="font-heading text-label-md text-ink">Saved evidence &amp; limitations</h3>{details}</div>{guidance}{jump(key,"View detailed observations")}</section>'
    quick_agents=[("1. Fear & Stress","Not measured","Capture time and filler observations only.","stress"),("2. Expression",light_count,"Lighting and scene movement; no facial emotion judgment.","expression"),("3. Confidence & Delivery",pace,"Estimated pace; confidence not measured.","confidence"),("4. Accuracy",score_text,"Reference coverage, not semantic correctness.","accuracy")]
    quick_agent_cards="".join(f'<button type="button" data-jump-tab="{key}" class="p-4 rounded-xl bg-canvas border border-border-hairline text-left"><div class="flex flex-wrap justify-between gap-1 mb-1"><span class="font-body text-label-md text-ink">{e(title)}</span><span class="font-mono text-mono-sm text-teal font-semibold">{e(val)}</span></div><p class="font-body text-body-sm text-ink-muted">{e(copy)}</p></button>' for title,val,copy,key in quick_agents)
    keep=list_rows(covered,"No demonstrated reference criteria recorded.",limit=3)
    fix=list_rows(missed,"No missing reference criteria recorded.",True,limit=3)
    drills=practice_drills(state)
    plan_intro = ("No calibrated competency score. " if state.get("custom_role") else "") + "Priorities use your saved answer evidence, not a hiring prediction."
    drill_cards = "".join(
        f'<article data-practice-drill class="p-4 rounded-xl bg-canvas border border-border-hairline flex flex-col gap-3 min-w-0">'
        f'<div class="flex flex-wrap items-center justify-between gap-2"><h3 class="font-heading text-body-md text-ink">Step {n} &middot; Q{i}: {e(title)}</h3>{badge("Practice","cobalt")}</div>'
        f'<p class="text-body-sm text-ink-muted">{e(reason)}</p><p class="text-body-sm text-ink"><strong>Try this:</strong> {e(action)}</p>'
        f'<div class="p-3 rounded-lg bg-surface-white border border-border-hairline"><h4 class="font-heading text-label-md text-ink">Practice example (fill in your own details)</h4><p class="text-body-sm text-ink-muted">{e(example)}</p></div>'
        f'<p class="text-body-sm text-ink-muted"><strong>Next-session target:</strong> {e(target)}</p>{jump("questions","Review Q"+str(i),i)}</article>'
        for n,(i,title,reason,action,example,target) in enumerate(drills,1))
    if drills:
        personalized=header("Personalized practice plan",plan_intro,"flag")+"<div class=\"flex flex-col gap-3\">"+drill_cards+"</div>"
    else:
        personalized=header("Goals & Next Drill","No saved answers to personalize. Complete a spoken answer to receive evidence-based priorities.","flag")+'<p class="text-body-sm text-ink-muted">Practice guide only: give your own example, explain your reasoning and verify the result.</p>'
    def plan_guide(fix_mode):
        return '<p class="text-body-sm text-ink-muted">Assessment guide only - no personalized result yet.</p>'+''.join(f'<div class="p-3.5 rounded-lg bg-canvas border border-border-hairline"><strong class="font-heading text-label-md">Q{q} &middot; {e(label)}</strong><p class="text-body-sm text-ink-muted">{e(msg)}</p></div>' for q,label,msg in planned_evidence(state,fix_mode))
    if not covered:keep+=plan_guide(False)
    if not missed:fix+=plan_guide(True)
    quick_preview="".join(f'<article data-report-preview class="p-4 rounded-xl bg-canvas border border-border-hairline flex flex-col gap-3"><div class="flex items-center justify-between gap-2">{badge("Q"+str(i+1),"cobalt")}{badge(str(p["score"])+" / 100" if p["score"] is not None else "Not scored")}</div><h3 class="font-heading text-body-lg text-ink">{e(questions[i].get("text","Question"))}</h3><p class="text-body-sm text-ink-muted">{e((rows[i].get("text") or ("No answer submitted." if p.get("planned") else "No spoken answer captured."))[:200])}</p><p class="font-body text-body-sm text-ink-muted">{e(str(p["matched"])+" of "+str(p["total"])+" reference points" if p["total"] else ("Planned criteria: "+", ".join(p.get("planned_labels",[])) if p.get("planned_labels") else "No numerical reference score."))}</p>{jump("questions","View answer and evidence",i+1)}</article>' for i,p in enumerate(ps[:3])) or '<p class="text-body-sm text-ink-muted">No submitted answers.</p>'
    def pillar(title,sym,headline,detail,body,color="cobalt"):
        return f'<div class="p-5 rounded-xl bg-canvas border border-border-hairline flex flex-col justify-between gap-4"><div class="flex items-center justify-between gap-3"><div class="flex items-center gap-3">{glyph(sym,color)}<div><h3 class="font-heading text-body-lg font-bold text-ink">{e(title)}</h3><span class="font-mono text-mono-sm text-{color}">{e(detail)}</span></div></div>{badge(headline,color)}</div><div class="p-4 rounded-lg bg-surface-white border border-border-hairline flex flex-col gap-3">{body}</div></div>'
    bars="".join(f'<div><div class="flex items-center justify-between text-body-sm mb-1.5"><span>Question {p["q"]}</span><span class="font-mono text-teal">{e(str(p["score"])+" / 100" if p["score"] is not None else "Not scored")}</span></div>{meter(p["score"],"Question "+str(p["q"]))}</div>' for p in ps) or '<p>No assessed questions.</p>'
    counts="".join(f'<div class="flex justify-between gap-2 text-body-sm"><span>Q{p["q"]}</span><span class="font-mono">{p["matched"]} / {p["total"]} matched</span></div>' for p in ps) or '<p>No reference checks.</p>'
    times="".join(f'<div class="flex justify-between gap-2 text-body-sm"><span>Q{p["q"]}</span><span class="font-mono">{e(str(p["pace"])+" wpm" if p["pace"] is not None else UNAVAILABLE)}</span></div>' for p in ps) or '<p>No captured timing.</p>'
    coverage_coaching="".join(f'<div class="flex justify-between gap-2 text-body-sm"><span>Q{i+1}</span>{badge("Available" if r.get("coaching") or r.get("clarity") else "Unavailable","teal" if r.get("coaching") or r.get("clarity") else "cobalt")}</div>' for i,r in enumerate(rows)) or '<p>No saved coaching.</p>'
    pillars=pillar(score_label,"fact_check",score_text,"Per-question scores",bars,"teal")+pillar("Voice delivery","graphic_eq",pace,"Estimated pace only",times)+pillar("Reference evidence","analytics",f"{matched}/{criteria}" if criteria else "Not scored","Matched reference criteria",counts)+pillar("Coaching availability","auto_awesome",str(coached),"Saved feedback",coverage_coaching,"teal")
    first=missed[0][0]-1 if missed else (0 if rows else None)
    orig=(rows[first].get("text") or "No captured answer.") if first is not None else "No captured answer."
    suggestion=((rows[first].get("coaching") or {}).get("outline") or rows[first].get("improvement")) if first is not None else None
    suggestion=suggestion or ("Revisit "+missed[0][1]+". Explain the reasoning and how you would verify the result." if missed else "Choose a specific example, explain the approach and verify the outcome.")
    compare=f'<div class="grid grid-cols-2 gap-4"><div class="p-5 rounded-xl bg-canvas border border-border-hairline"><h3 class="font-heading text-body-lg text-ink">Before &middot; saved answer</h3><p class="ic-report-transcript mt-3">{e(orig)}</p></div><div class="p-5 rounded-xl bg-teal-soft/45 border border-teal/20"><h3 class="font-heading text-body-lg text-teal">After &middot; practice guidance</h3><p class="mt-3 text-body-md text-ink">{e(suggestion)}</p><p class="mt-2 text-body-sm text-ink-muted">Use your own words and actual evidence. This is guidance, not a fabricated answer.</p></div></div>'
    def phases_camera():
        return "".join(f'<div class="p-4 rounded-xl bg-canvas border border-border-hairline"><h3 class="font-heading text-label-md">{e(LIGHT[k])}</h3><p class="font-mono text-body-lg">{str(v)+" observation(s)" if nlights else "Not captured"}</p><p class="text-body-sm text-ink-muted">{e(LIGHT_HELP[k])}</p></div>' for k,v in obs["lights"].items())
    def phases_timing():return "".join(f'<div class="p-4 rounded-xl bg-canvas border border-border-hairline"><h3 class="font-heading text-label-md">Q{p["q"]} &middot; dictation time</h3><p class="font-mono text-body-lg">{e(str(p["seconds"])+"s" if p["seconds"] is not None else UNAVAILABLE)}</p><p class="text-body-sm text-ink-muted">Includes pauses; not a stress indicator.</p></div>' for p in ps[:3]) or '<p>No saved timing.</p>'
    def evidence_title(title,copy,content,sym,color):return header(title,copy,sym,color=color)+content
    questions_html="".join(detail_question(i+1,r,questions[i],ps[i]) for i,r in enumerate(rows)) or '<p>No submitted answers.</p>'
    article=state.get("article") if state.get("article") in ARTICLES else "improve-your-answer"
    recommended=list(dict.fromkeys([article,"common-mistakes","clear-wording","improve-your-answer"]))
    article_html="".join(f'<article class="p-4 rounded-xl bg-canvas border border-border-hairline flex flex-col gap-3">{glyph("menu_book")}<h3 class="font-heading text-body-lg">{e(ARTICLES[a][0])}</h3><p class="text-body-sm text-ink-muted">{e(ARTICLES[a][1])}</p>{link("/articles/"+a,"Read guide")}</article>' for a in recommended if a in ARTICLES)
    return {
      "QUESTION_COUNT":qcount,"ANSWER_COUNT":answer_count,"PACE":pace,"FILLERS":fillers,"RUBRIC_WORD":e(rubric_word),
      "CHART_DATA":e(json.dumps({"overall":value,"points":[{"q":p["q"],"score":p["score"],"matched":p["matched"],"criteria":p["total"],"pace":p["pace"],"seconds":p["seconds"],"status":"Not answered" if p.get("planned") else "Skipped" if p["skipped"] else "Saved AI rubric" if rows[i].get("review_source")=="llm" else "Reference assessed" if p["score"] is not None else "Not scored","prompt":p.get("prompt",""),"planned_labels":p.get("planned_labels",[])} for i,p in enumerate(ps)]},separators=(",",":"))),
      "HERO_POINTS":"".join(f'<span>Q{p["q"]}: {p["score"] if p["score"] is not None else "N/A"}</span>' for p in ps[:3]),
      "ANALYTICS_HEADER":header("Quick Report Preview & Analytics","Custom role coaching: no calibrated competency score; review saved transcripts and delivery observations." if state.get("custom_role") else "Reference coverage and recorded delivery observations from this interview.","monitoring",badge(score_text)),
      "ANALYTICS_METRICS":metrics(met),"TELEMETRY":strip(tele),
      "ANALYTICS_AGENTS":'<div class="col-span-7 rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col gap-4">'+header("Four-Agent Quick Preview","Four report perspectives, not four independent model grades.","hub",jump("agents","Open Full Agent Review"),"teal","h3")+'<div class="grid grid-cols-2 gap-3.5">'+quick_agent_cards+'</div></div>',
      "ANALYTICS_STRENGTHS":'<div class="col-span-5 rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col gap-4">'+header("Strengths & Priority","Actual reference evidence.","verified",jump("breakdown","Details"),"cobalt","h3")+list_rows(covered,"No recorded strengths.",limit=1)+list_rows(missed,"No missed points recorded.",True,limit=1)+'</div>',
      "PREVIEW_HEADER":header(f"Questions Quick Preview ({spoken} answered)",("First three submitted questions; open All Questions for the rest." if len(ps)>3 else "Select a question or open the full evidence and transcript."),"forum",jump("questions","View all questions"),"teal"),
      "QUESTION_PREVIEW":quick_preview,"BREAKDOWN_HEADER":header("Competency & Rubric Breakdown","Reference evidence and descriptive delivery observations; not independent competency grades.","analytics",badge(score_text)),
      "BREAKDOWN_STRIP":'<div class="grid grid-cols-4 divide-x divide-border-hairline rounded-xl bg-canvas border border-border-hairline py-3">'+strip([("Matched criteria",f"{matched}/{criteria}" if criteria else "Not assessed","fact_check"),("Reviewed",f"{assessed}/{slots}","assignment_turned_in"),("Capture pace",pace,"speed"),("Coaching available",str(coached),"auto_awesome")])+'</div>',
      "PILLARS":pillars,
      "STRENGTH_PANEL":'<section class="col-span-6 rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col gap-4">'+header("Verified Key Strengths","Demonstrated reference points and saved excerpts.","verified",badge(str(len(covered))+" recorded"),"teal")+keep+'</section>',
      "PRIORITY_PANEL":'<section class="col-span-6 rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col gap-4">'+header("Improvement Priorities","Reference points to revisit.","flag",badge(str(len(missed))+" recorded","cobalt"))+fix+'</section>',
      "COACHING_HEADER":header("AI Coaching & Practice Guidance","Original saved answer alongside an actionable practice outline.","auto_awesome",color="teal"),
      "COACHING_COMPARE":compare,
      "AGENT_STRESS":agent("1. Fear & Stress Agent","Delivery observations only. Fear and stress are not inferred.","monitor_heart",stress_m,"Not measured",evidence_log(voice_points[:3],"stress",compact=True),"stress",next_practice=stress_action),
      "AGENT_EXPRESSION":agent("2. Expression Agent","Local camera lighting and scene movement. No facial emotion analysis.","face",camera_m,light_count,evidence_log(camera_points[:3],"camera",compact=True),"expression","teal",camera_action),
      "AGENT_CONFIDENCE":agent("3. Confidence & Delivery Agent","Captured speech observations, not a confidence rating.","record_voice_over",delivery_m,pace,evidence_log(delivery_points[:3],"stress",compact=True),"confidence","teal",delivery_action),
      "AGENT_ACCURACY":agent("4. Accuracy Agent","Saved question-specific reference checks only.","fact_check",accuracy_m,score_text,list_rows(covered,"No recorded strengths.",limit=1)+list_rows(missed,"No missed criteria recorded.",True,limit=1),"accuracy",next_practice=accuracy_action),
      "STRESS_METRICS":metrics(stress_m,True),
      "STRESS_CHART":'<div class="col-span-7 flex flex-col justify-between gap-4">'+header("Capture Time by Question","Actual dictation durations; not response latency or a stress curve.","show_chart")+'<div class="p-4 rounded-xl bg-canvas border border-border-hairline">'+chart_timing(ps)+'</div></div>',
      "STRESS_PHASES":'<div class="col-span-5 flex flex-col gap-3">'+phases_timing()+'</div>',
      "STRESS_EVIDENCE":evidence_title("Recorded Evidence - Where & When","Question-indexed observations; exact speech timestamps and stress measurements are unavailable.",evidence_log(ps,"stress"),"monitor_heart","cobalt"),
      "CAMERA_METRICS":metrics(camera_m,True),
      "CAMERA_CHART":'<div class="col-span-7 flex flex-col justify-between gap-4">'+header("Camera Lighting by Question","Saved per-answer lighting categories, not a continuous camera recording.","visibility",color="teal")+'<div class="p-4 rounded-xl bg-canvas border border-border-hairline">'+chart_light(ps)+'</div></div>',
      "CAMERA_PHASES":'<div class="col-span-5 flex flex-col gap-3">'+phases_camera()+'</div>',
      "CAMERA_EVIDENCE":evidence_title("Recorded Visual Evidence - Where & When","Local lighting and recent scene movement only; no facial expressions, gaze or posture judged. Camera observations do not affect your score.",evidence_log(ps,"camera"),"videocam","teal"),
      "CONFIDENCE_PANEL":header("Confidence & Delivery","Descriptive voice observations only; confidence is not inferred.","record_voice_over",color="teal")+'<div class="grid grid-cols-4 gap-4">'+metrics(delivery_m)+'</div><div class="grid grid-cols-12 gap-6"><div class="col-span-7 p-4 rounded-xl bg-canvas border border-border-hairline">'+chart_timing(ps)+'</div><div class="col-span-5 flex flex-col gap-3">'+evidence_log(ps,"stress")+'</div></div>',
      "QUESTIONS_HEADER":header(f"All Questions ({qcount})","Expand submitted questions to see your transcript, coaching and reference evidence.","forum",badge(answer_count),"teal"),
      "QUESTIONS":questions_html,
      "GOALS_PANEL":personalized+link(retry_url,"Practice again",True),
      "ARTICLES_PANEL":header("Prep Articles","Read practical guidance before a repeat interview.","menu_book")+'<div class="grid grid-cols-3 gap-4">'+article_html+'</div>',
      "HISTORY_PANEL":header("Interview History","This report is saved to your account. Review earlier sessions and compare matching attempts.","history",color="teal")+'<div class="flex flex-wrap gap-2">'+link("/guest/history","View Interview History",True)+link("/my-progress","My Progress")+'</div>'
    }
