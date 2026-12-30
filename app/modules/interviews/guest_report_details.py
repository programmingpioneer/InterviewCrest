"""Detailed report views derived from the approved Stitch report sections.
Only stored, owned evidence; absent measurements never become synthetic scores.
"""
from urllib.parse import urlencode
from .custom_role import retry_fields
from collections import Counter
import json
from . import guest
from .guest_content import LEVELS
from .guest_progress import comparison_key, previous_comparisons
from .guest_report_plan import completion_points, plan_rows, planned_check_labels
from .guest_practice_plan import answer_drill
from .guest_report_view import (
    e, icon, badge, glyph, header, jump, link, metric, meter,
    observation_data, seconds, UNAVAILABLE, LIGHT, FILLER, WORDS,
)

def label_score(value):
    return f"{value} / 100" if value is not None else "Not scored"

def metric_grid(items):
    return '<div class="grid grid-cols-4 gap-4 items-stretch">'+''.join(metric(*item, standalone=True) for item in items)+'</div>'

def graph(points, field, unit, title, maximum=None):
    valid=[p[field] for p in points if p.get(field) is not None]
    if not valid:
        if not points:return '<div class="ic-report-empty-chart"><p>No measured values or planned questions available.</p></div>'
        step=536/max(1,len(points))
        labels=''.join(f'<rect x="{60+step*(i+.16):.1f}" y="36" width="{max(10,step*.65):.1f}" height="138" rx="5" fill="#f0f3f7" stroke="#d8dfec" stroke-dasharray="5 4"/><text x="{60+step*(i+.5):.1f}" y="110" text-anchor="middle" class="ic-score-svg-label">N/A</text><text x="{60+step*(i+.5):.1f}" y="204" text-anchor="middle" class="ic-score-svg-label">{e(p.get("label","Q"+str(i+1)))}</text>' for i,p in enumerate(points))
        return f'<svg viewBox="0 0 640 222" class="w-full" role="img" aria-label="{e(title)} - planned slots, no measured values">{labels}</svg><p class="text-body-sm text-ink-muted">Planned slots shown; no measured values available.</p>'
    maximum=maximum or max(1,max(valid)*1.15)
    step=536/max(1,len(points));x=lambda i:60+step*(i+.5)
    y=lambda v:177-140*v/maximum
    output=[f'<svg viewBox="0 0 640 222" class="w-full" role="img" aria-label="{e(title)}">']
    for fraction in (0,.25,.5,.75,1):
        yy=y(maximum*fraction)
        output.append(f'<line x1="55" x2="604" y1="{yy:.2f}" y2="{yy:.2f}" stroke="#d8dfec"/><text x="47" y="{yy+4:.2f}" text-anchor="end" class="ic-score-svg-label">{round(maximum*fraction):g}</text>')
    for i,p in enumerate(points):
        xx=x(i);v=p.get(field)
        output.append(f'<text x="{xx:.2f}" y="204" text-anchor="middle" class="ic-score-svg-label">{e(p.get("label","Q"+str(i+1)))}</text>')
        if v is None:
            output.append(f'<text x="{xx:.2f}" y="164" text-anchor="middle" class="ic-score-svg-label">N/A</text>');continue
        yy=y(v)
        if i and points[i-1].get(field) is not None:
            output.append(f'<line x1="{x(i-1):.2f}" x2="{xx:.2f}" y1="{y(points[i-1][field]):.2f}" y2="{yy:.2f}" stroke="#1e40af" stroke-width="2.5"/>')
        output.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="5" fill="#fff" stroke="#006a61" stroke-width="2"><title>{e(p.get("label","Q"+str(i+1)))}: {e(v)} {e(unit)}</title></circle><text x="{xx:.2f}" y="{yy-10:.2f}" text-anchor="middle" class="ic-score-svg-value">{e(v)}</text>')
    return ''.join(output)+'</svg>'

def section_chart(title,copy,symbol,svg,side):
    # Same two-column chart / evidence layout as the exported detail screens.
    return f'<section class="rounded-xl bg-surface-white border border-border-hairline p-6 grid grid-cols-12 gap-6 items-stretch"><div class="col-span-7 flex flex-col justify-between gap-4">{header(title,copy,symbol)}<div class="p-4 rounded-xl bg-canvas border border-border-hairline">{svg}</div></div><div class="col-span-5 flex flex-col gap-3">{side}</div></section>'

def side_card(title,value,copy,color="teal"):
    return f'<div class="p-4 rounded-xl bg-canvas border border-border-hairline"><div class="flex flex-wrap items-center justify-between gap-2"><h3 class="font-heading text-label-md text-ink">{e(title)}</h3>{badge(value,color)}</div><p class="font-body text-body-sm text-ink-muted mt-2">{e(copy)}</p></div>'

def timeline(title,copy,symbol,rows):
    blocks=[]
    for idx,name,note,excerpt,good in rows:
        color="teal" if good else "cobalt"
        blocks.append(f'<article class="ic-detail-timeline-row border border-border-hairline rounded-xl bg-canvas p-4 grid gap-3"><div class="flex items-start gap-3">{glyph("fact_check",color)}<div class="min-w-0"><span class="font-mono text-mono-sm text-{color}">Q{idx} &middot; Question-indexed</span><h3 class="font-heading text-label-md text-ink">{e(name)}</h3><p class="text-body-sm text-ink-muted">{e(note)}</p></div></div><div class="p-3 rounded-lg bg-surface-white border border-border-hairline"><span class="font-body text-label-sm text-ink-muted">Saved transcript evidence</span><p class="ic-report-transcript">{e(excerpt or "No transcript captured.")}</p>{jump("questions","Review answer",idx)}</div></article>')
    return '<section class="rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col gap-4">'+header(title,copy,symbol,badge(f"{len(rows)} observations"))+(''.join(blocks) or '<p class="ic-report-empty-chart">No saved evidence for this interview.</p>')+'</section>'

def questions_layout(state,ps):
    cards=[];compare=[]
    for i,(row,q,p) in enumerate(zip(plan_rows(state),state["questions"],ps),1):
        score=label_score(p["score"]);score="Not assessed" if p.get("planned") else score;pace=f'{p["pace"]} wpm' if p["pace"] is not None else UNAVAILABLE
        fillers=f'{p["fillers"]} token(s)' if p["fillers"] is not None else "Not captured"
        capture=f'{p["seconds"]:g}s' if p["seconds"] is not None else UNAVAILABLE
        kind=q.get("kind","main").replace("-"," ").title()
        if i<=3:
            compare.append(f'<button type="button" data-jump-tab="questions" data-jump-question="{i}" class="ic-report-question-compare p-4 rounded-xl border border-border-hairline bg-surface-white text-left"><div class="flex flex-wrap items-center justify-between gap-2"><strong class="font-heading text-label-md">Q{i} &middot; {e(kind)}</strong>{badge(score)}</div><p class="text-body-sm text-ink-muted mt-2">{e(capture)} &middot; {e(pace)} &middot; {e(fillers)}</p></button>')
        checks=(row.get("coverage") or {}).get("checks",[])
        evidence=[]
        for check in checks:
            detected=check.get("detected") is True
            excerpt=check.get("evidence")
            color="teal" if detected else "cobalt"
            evidence.append(f'<div class="p-3.5 rounded-lg bg-{color}-soft/45 border border-{color}/20"><span class="font-body text-label-sm text-{color}">{e(check.get("label","Reference criterion"))} &middot; {"Demonstrated" if detected else "Not demonstrated"}</span><p class="text-body-sm text-ink-muted">{e(excerpt or "No matching saved excerpt.")}</p></div>')
        transcript=row.get("text") or ("No answer submitted for this planned question." if row.get("planned") else "No spoken answer captured before the limit." if row.get("skipped") else "No transcript captured.")
        if row.get("planned"):
            evidence=[f'<div class="p-3.5 rounded-lg bg-canvas border border-border-hairline"><span class="font-body text-label-sm text-ink-muted">{e(label)} &middot; Not assessed</span><p class="text-body-sm text-ink-muted">No answer evidence available yet.</p></div>' for label in planned_check_labels(q)]
        clarity=row.get("clarity") or {};coaching=row.get("coaching") or {}
        guidance=row.get("improvement") or coaching.get("next_step") or ("Practice guide (not personal feedback): "+str(q.get("guidance") or "Explain your approach, give a concrete example and verify the result.") if row.get("planned") else "No personalized coaching available. Review the reference criteria and try again.")
        review_label = {"pending":"Extra review pending; saved guidance is available.",
                        "complete":"Extra review completed.",
                        "fallback":"Extra review unavailable; saved guidance remains available.",
                        "reference_only":"Saved practice guidance; no extra review.",
                        "not_answered":"No answer review."}[guest.answer_review_status(row)]
        coaching_html=f'<p class="text-label-sm text-ink-muted" data-answer-review>{e(review_label)}</p><p class="text-body-sm text-ink-muted">{e(guidance)}</p>'
        if coaching.get("outline"):coaching_html+=f'<p class="text-body-sm text-ink-muted">{e(coaching["outline"])}</p>'
        if coaching.get("next_step") and coaching["next_step"]!=guidance:coaching_html+=f'<p class="text-body-sm text-ink-muted">{e(coaching["next_step"])}</p>'
        if clarity.get("feedback"):coaching_html+=f'<p class="text-body-sm text-ink-muted">{e(clarity["feedback"])}</p>'
        if clarity.get("evidence"):coaching_html+=f'<p class="text-body-sm text-ink-muted"><q>{e(clarity["evidence"])}</q></p>'
        for v in row.get("model_evidence") or []:
            if v.get("evidence"):coaching_html+=f'<p class="text-body-sm text-ink-muted">{e(v.get("label","AI-identified evidence"))}: <q>{e(v["evidence"])}</q></p>'
        for v in coaching.get("observations") or []:
            if v.get("excerpt"):coaching_html+=f'<p class="text-body-sm text-ink-muted">{e(v.get("label","Observation"))}: <q>{e(v["excerpt"])}</q></p>'
        sidebar_coaching=coaching_html
        drill=answer_drill(row,q)
        if drill:
            _,_,title,reason,action,example,target=drill
            coaching_html+=(
                f'<div class="mt-3 p-3 rounded-lg bg-surface-white border border-border-hairline flex flex-col gap-2"><h4 class="font-heading text-label-md text-ink">{"Practice again" if row.get("skipped") else "What to improve"}</h4>'
                f'<p class="text-body-sm text-ink-muted">{e(reason)}</p><p class="text-body-sm text-ink">{e(action)}</p>'
                '<h4 class="font-heading text-label-md text-ink">Practice example (fill in your own details)</h4>'
                f'<p class="text-body-sm text-ink-muted">{e(example)}</p><p class="text-body-sm text-ink-muted"><strong>Next-session target:</strong> {e(target)}</p></div>')
        elif row.get("planned"):
            coaching_html+='<p class="text-body-sm text-ink-muted">Practice guide only. This question has no recorded answer and has not been assessed.</p>'
        opened=" open" if len(ps)<=3 or i==1 else ""
        cards.append(f'<details id="report-question-{i}" data-report-question class="ic-report-question ic-report-question-deep rounded-xl bg-surface-white border border-border-hairline"{opened}><summary class="p-5 flex items-start justify-between gap-3"><div class="flex items-start gap-3 min-w-0">{glyph("forum","teal",True)}<div class="min-w-0"><span class="text-label-sm text-ink-muted">Q{i} &middot; {e(kind)} &middot; {e("Not answered" if row.get("planned") else str(p["matched"])+" / "+str(p["total"])+" reference checks")}</span><h3 class="font-heading text-body-lg text-ink">{e(q.get("text","Question"))}</h3></div></div>{badge(score)}{icon("expand_more")}</summary><div class="p-5 border-t border-border-hairline grid grid-cols-12 gap-5"><div class="col-span-7 flex flex-col gap-3"><div role="group" aria-label="Answer views" class="flex flex-wrap gap-2"><button type="button" data-answer-tab="transcript" aria-pressed="true" class="ic-answer-tab">Your transcript</button><button type="button" data-answer-tab="improve" aria-pressed="false" class="ic-answer-tab">Improve answer</button></div><div data-answer-panel="transcript" class="p-4 rounded-xl bg-canvas border border-border-hairline"><span class="font-mono text-mono-sm text-cobalt">Full saved answer &middot; no word timestamps</span><p class="ic-report-transcript mt-2">{e(transcript)}</p></div><div data-answer-panel="improve" hidden class="p-4 rounded-xl bg-canvas border border-border-hairline">{coaching_html}</div><h4 class="font-heading text-label-md">Reference evidence</h4>{"".join(evidence) or "<p class=\"text-body-sm text-ink-muted\">No numerical reference criteria available.</p>"}</div><aside class="col-span-5 flex flex-col gap-3"><div class="p-4 rounded-xl bg-canvas border border-border-hairline"><h4 class="font-heading text-label-md mb-3">Recorded delivery</h4><div class="grid grid-cols-2 gap-3">{strip_metric("Capture time",capture)}{strip_metric("Capture pace",pace)}{strip_metric("Filler tokens",fillers)}{strip_metric("Onset latency",UNAVAILABLE)}</div></div><div class="p-4 rounded-xl bg-teal-soft/45 border border-teal/20"><h4 class="font-heading text-label-md text-teal">What worked</h4><p class="text-body-sm text-ink-muted">{e(next((c.get("label","Reference point") for c in checks if c.get("detected")), "No demonstrated reference point recorded."))}</p></div><div class="p-4 rounded-xl bg-cobalt-soft/45 border border-cobalt/20"><h4 class="font-heading text-label-md text-cobalt">Next practice</h4>{sidebar_coaching}</div></aside></div></details>')
    return '<div class="grid grid-cols-3 gap-4">'+''.join(compare)+'</div>'+(''.join(cards) or '<section class="ic-report-empty-chart">No submitted answers for this interview.</section>')

def strip_metric(name,value):
    return f'<div class="min-w-0"><span class="font-body text-label-sm text-ink-muted block">{e(name)}</span><strong class="font-mono text-mono-sm text-ink">{e(value)}</strong></div>'

def history_layout(entries,identifier):
    comparisons=previous_comparisons(entries)
    anchor=next((x for x in entries if str(x[0])==str(identifier)),None)
    key=comparison_key(anchor[2],anchor[3],anchor[4]) if anchor else None
    group=[x for x in entries if key is not None and comparison_key(x[2],x[3],x[4])==key]
    times=Counter(x[1] for x in group)
    group=sorted((x for x in group if times[x[1]]==1),key=lambda x:x[1])[-6:]
    progress=[{"label":f"Attempt {i+1}","score":guest.score_for(x[3])["value"]} for i,x in enumerate(group)]
    delta=progress[-1]["score"]-progress[0]["score"] if len(progress)>=2 and all(x["score"] is not None for x in progress) else None
    current_obs=observation_data(anchor[3]) if anchor else {}
    pace=current_obs.get("pace");filler=current_obs.get("fillers")
    metrics=metric_grid([
      ("Saved sessions",str(len(entries)),"Only interviews owned by your account.","history","teal"),
      ("Comparable change",f"{delta:+d} pts" if delta is not None else "Not available","Same complete reference plan only.","trending_up","cobalt"),
      ("Current capture pace",f"{pace} wpm" if pace is not None else UNAVAILABLE,"Estimated from transcript and capture time.","speed","teal"),
      ("Current filler tokens",str(filler) if filler is not None else "Not captured","Literal tokens in saved voice text.","graphic_eq","cobalt"),
    ])
    if len(progress)>=2:
        trend=graph(progress,"score","points","Comparable reference coverage by attempt",100)
    else:
        baseline=progress[0]["score"] if progress else None
        trend=graph([{"label":"Baseline","score":baseline},{"label":"Future repeat","score":None}],"score","points","Comparable plan - future attempt not recorded",100)+'<p class="text-body-sm text-ink-muted">No comparable trend yet. Finish a reference interview, then repeat the identical plan. The future slot is not a saved result.</p>'
    milestones=''.join(side_card(x[1].strftime("%d %b %Y"),label_score(guest.score_for(x[3])["value"]),"Matching reference plan, not a cross-role comparison.") for x in group[-3:])
    trend_section='<section class="rounded-xl bg-surface-white border border-border-hairline p-6 flex flex-col gap-5">'+header("Comparable Score Trajectory & Milestone Evidence","Only completed matching role, focus, duration, reference plan and rubric versions are compared.","trending_up")+f'<div class="p-4 rounded-xl bg-canvas border border-border-hairline">{trend}</div><div class="grid grid-cols-3 gap-4">{milestones}</div></section>'
    rows=[]
    for sid,created,role_id,state,pending in entries:
        score=guest.score_for(state);val=score["value"];obs=observation_data(state)
        title=f'{state["role"]} - {LEVELS.get(state["level"],state["level"])}'
        date=created.strftime("%d %b %Y, %H:%M UTC")
        duration=state.get("duration_seconds") or 60
        mode="Full Interview (15 min)" if duration==900 else f"Quick Practice ({duration//60} min)"
        status="Pending analysis" if pending else "Report ready"
        comparison=comparisons.get(sid)
        change=(f"{comparison[1]:+d} pts vs comparable practice" if comparison else "No comparable previous attempt")
        checks=[c for r in state.get("answers",[]) if not r.get("skipped") for c in (r.get("coverage") or {}).get("checks",[])]
        strength=next((c.get("label","Reference point") for c in checks if c.get("detected")),"No demonstrated criterion saved")
        next_focus=next((c.get("label","Reference point") for c in checks if not c.get("detected")),"Review your saved evidence")
        report="/guest/report/"+str(sid)
        retry="/guest/setup?"+urlencode({**retry_fields(state),"role":role_id,"level":state["level"],"article":state.get("article",""),"duration":duration,"focus":state["focus"],"tracks":",".join(state.get("focus_tracks",[]))})
        info={"title":title,"meta":f"{date} | {mode} | {guest.spoken_count(state)} answers | {status}","score":label_score(val)+" · "+score["label"],"note":f"{change}. {strength}. Next: {next_focus}.","url":report+"#questions"}
        rows.append(f'<article data-history-record data-mode="{duration}" data-status="{e("pending" if pending else "ready")}" class="ic-report-history-row rounded-xl bg-surface-white border border-border-hairline p-5 flex flex-col gap-3"><div class="flex flex-wrap items-center justify-between gap-4"><div class="flex items-start gap-3 min-w-0">{glyph("history","teal",True)}<div class="min-w-0"><div class="flex flex-wrap gap-2">{badge(mode,"cobalt")}{badge(status,"cobalt" if pending else "teal")}</div><h3 class="font-heading text-body-lg text-ink mt-2">{e(title)}</h3><p class="text-body-sm text-ink-muted">{e(date)} &middot; {guest.spoken_count(state)} answers &middot; {e(change)}</p></div></div><div class="flex flex-wrap items-center gap-2"><strong class="font-mono text-teal">{e(label_score(val))}<span class="block text-body-sm text-ink-muted">{e(score["label"])}</span></strong><button type="button" class="ic-answer-tab" data-history-preview="{e(json.dumps(info,separators=(",",":")))}">Quick Preview</button>{link(report+"#questions","View Full Report",True)}{link(retry,"Practice Again")}</div></div><div class="grid grid-cols-2 gap-3"><div class="p-3 rounded-lg bg-canvas border border-border-hairline"><span class="text-label-sm text-teal">Demonstrated reference point</span><p class="text-body-sm">{e(strength)}</p></div><div class="p-3 rounded-lg bg-canvas border border-border-hairline"><span class="text-label-sm text-cobalt">Next practice</span><p class="text-body-sm">{e(next_focus)}</p></div></div></article>')
    filters='<div class="rounded-xl bg-surface-white border border-border-hairline p-4 ic-report-history-filters"><label>Search interviews<input id="report-history-search" type="search" placeholder="Search role, date or score" autocomplete="off"></label><label>Format<select id="report-history-mode"><option value="">All formats</option><option value="60">Quick Practice (1 min)</option><option value="300">Quick Practice (5 min)</option><option value="900">Full Interview (15 min)</option></select></label><label>Status<select id="report-history-status"><option value="">All statuses</option><option value="ready">Report ready</option><option value="pending">Pending analysis</option></select></label><p id="report-history-count" role="status"></p></div>'
    preview='<section id="report-history-preview" hidden class="rounded-xl bg-ink text-surface-white border border-dark-border p-6 flex flex-wrap items-center justify-between gap-4"><div><span class="font-mono text-mono-sm text-teal-soft">Quick Preview</span><h3 id="history-preview-title" class="font-heading text-body-lg"></h3><p id="history-preview-meta" class="text-body-sm text-dark-text-muted"></p><p id="history-preview-note" class="text-body-sm text-dark-text-muted"></p><strong id="history-preview-score" class="text-body-lg text-teal-soft"></strong></div><a id="history-preview-report" class="px-5 py-2.5 rounded-full bg-cobalt text-surface-white font-body text-label-md" href="/guest/history">View Full Report</a></section>'
    return metrics+trend_section+filters+preview+('<div class="flex flex-col gap-4">'+''.join(rows)+'</div>' if rows else '<div class="ic-report-empty-chart">No saved interviews yet.</div>')+'<p id="report-history-empty" hidden class="ic-report-empty-chart">No interviews match these filters.</p><div class="flex flex-wrap gap-2">'+link("/guest/history","Account history")+link("/my-progress","My Progress")+'</div>'

def report_details(state,retry,identifier,entries):
    obs=observation_data(state);ps=completion_points(state,obs["points"]);rows=plan_rows(state)
    pace=f'{obs["pace"]} wpm' if obs["pace"] is not None else UNAVAILABLE
    fillers=str(obs["fillers"]) if obs["fillers"] is not None else "Not captured"
    duration=seconds(obs["captured_ms"])
    # Direct speech clarity and perceived confidence are not measurable from these records.
    delivery=metric_grid([("Speaking pace",pace,"Estimated pace, includes pauses.","speed","teal"),("Speech clarity",UNAVAILABLE,"Acoustic clarity and ASR confidence not stored.","record_voice_over","cobalt"),("Capture time",duration,"Saved dictation duration, not onset latency.","schedule","teal"),("Filler tokens",fillers,"Literal recognized tokens, not an emotional score.","graphic_eq","cobalt")])
    side=''.join(side_card(f'Q{p["q"]}',f'{p["pace"]} wpm' if p["pace"] is not None else UNAVAILABLE,f'{p["seconds"]:g}s capture, {p["fillers"]} filler token(s).' if p["seconds"] is not None and p["fillers"] is not None else "No measured speech pace.") for p in ps[:3])
    delivery+=section_chart("Speaking Pace & Cadence by Question","Question-level estimated capture pace. No word timestamps or benchmark band.","show_chart",graph(ps,"pace","wpm","Estimated speaking pace by question"),side)
    delivery+=timeline("Recorded Delivery Evidence - Where & When","Exact saved excerpts and question boundaries; timing inside an answer is not available.","record_voice_over",[(i,"Capture observations",f'{p["pace"]} wpm estimated; {p["fillers"]} filler token(s).' if p["pace"] is not None and p["fillers"] is not None else "Speech measurements unavailable.",r.get("text",""),p["pace"] is not None) for i,(r,p) in enumerate(zip(rows,ps),1)])
    checked=sum(p["total"] for p in ps);matched=sum(p["matched"] for p in ps);scoring=guest.score_for(state);score=scoring["value"];score_label=scoring["label"]
    accuracy=metric_grid([("Transcript ASR accuracy",UNAVAILABLE,"No verified ASR ground truth or confidence saved.","graphic_eq","cobalt"),("Camera tracking lock",UNAVAILABLE,"Face tracking and landmark precision are not stored.","visibility","teal"),("Timing precision",UNAVAILABLE,"Capture duration saved, precision benchmark unavailable.","timer","cobalt"),("Reference evidence",f"{matched}/{checked}" if checked else "Not scored","Actual matched criteria, not an agent confidence score.","fact_check","teal")])
    side=''.join([side_card("Fear & Stress","Not measured","No emotional state is inferred.","cobalt"),side_card("Expression & Camera",f'{sum(obs["lights"].values())} captured',"Scene observations, not tracking accuracy."),side_card("Confidence & Delivery",pace,"Capture pace estimate, not confidence."),side_card("Accuracy",label_score(score),"Saved reference coverage.")])
    accuracy+=section_chart("Reference Evidence Coverage by Question","Actual saved reference scores; no agent signal confidence percentage.","analytics",graph(ps,"score","points","Reference coverage by question",100),side)
    audit=[]
    for i,(r,p) in enumerate(zip(rows,ps),1):
        checks=(r.get("coverage") or {}).get("checks",[])
        excerpt=next((c.get("evidence") for c in checks if c.get("detected") and c.get("evidence")),None)
        audit.append((i,"Saved rubric evidence",f'{p["matched"]} / {p["total"]} criteria demonstrated.' if p["total"] else "No numerical rubric for this answer.",excerpt or r.get("text",""),bool(excerpt)))
    accuracy+=timeline("Saved Evidence Audit - How Coverage Was Calculated","Actual question-linked criteria and transcript evidence, not a calibrated accuracy audit.","fact_check",audit)
    lighting=sum(obs["lights"].values())
    motion_count=sum(obs["motions"].values())
    motion_summary=f'{obs["motions"]["steady"]} steady / {obs["motions"]["movement"]} movement' if motion_count else UNAVAILABLE
    def snapshot(value,unit,label,description,items,percent=None):
        return {"value":str(value) if value is not None else "—","unit":unit,"label":label,"description":description,"items":items,"percent":percent}
    snapshots={
      "stress":snapshot(obs["fillers"],"tokens","Captured filler tokens","No fear, stress or onset latency inferred.",[["Response latency",UNAVAILABLE],["Speaking pauses",UNAVAILABLE],["Filler tokens",fillers],["Self-reported stress",UNAVAILABLE]]),
      "expression":snapshot(lighting if lighting else None,"observed","Lighting observations","No facial expression, gaze or posture inference.",[["Face visibility",UNAVAILABLE],["Camera lighting",f"{lighting} captured" if lighting else "Not captured"],["Smiles & brows",UNAVAILABLE],["Scene movement",motion_summary]]),
      "confidence":snapshot(obs["pace"],"wpm","Estimated capture pace","Includes capture pauses; not a confidence score.",[["Pace",pace],["Speech clarity",UNAVAILABLE],["Capture time",duration],["Filler tokens",fillers]]),
      "accuracy":snapshot(score,"/ 100",score_label,"Not an ASR or four-agent accuracy percentage.",[["ASR accuracy",UNAVAILABLE],["Camera tracking",UNAVAILABLE],["Timing precision",UNAVAILABLE],["Reference checks",f"{matched}/{checked}" if checked else "Not scored"]],score),
      "questions":snapshot(score,"/ 100",score_label,"Actual answers and saved rubric evidence.",[["Questions answered",f"{guest.spoken_count(state)}/{guest.turn_count(state)}"],["Matched criteria",f"{matched}/{checked}" if checked else "Not assessed"],["Capture time",duration],["Filler tokens",fillers]],score),
      "history":snapshot(len(entries),"sessions","Saved account interviews","Only comparable complete reference plans are compared.",[["Saved sessions",str(len(entries))],["Current score",label_score(score)],["Capture pace",pace],["Filler tokens",fillers]])
    }
    return {
      "DETAIL_HERO":e(json.dumps(snapshots,separators=(",",":"))),
      "CONFIDENCE_DETAIL":delivery,
      "ACCURACY_DETAIL":accuracy,
      "QUESTIONS_DETAIL":questions_layout(state,ps),
      "HISTORY_DETAIL":history_layout(entries,identifier),
    }
