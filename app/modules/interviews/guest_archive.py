"""Owner-only Stitch archive. Metrics derive from stored evidence, not sample results."""
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from .custom_role import retry_fields

from . import guest
from .guest_content import ARTICLES, LEVELS, FOCUSES
from .guest_focus_tracks import focus_description
from .guest_progress import comparison_key, previous_comparisons
from .guest_report_view import observation_data
from .history import fill

TEMPLATES=Path(__file__).resolve().parents[2]/"templates"
MODES={60:("drill","Drill · 1m"),300:("quick","Quick Practice · 5m"),900:("full","Full Interview · 15m")}

def e(v):
    return escape(str(v),quote=True)

def score_text(value):
    return f"{value} / 100" if value is not None else "Not assessed"

def matching_group(entries, comparisons):
    # Prefer the most recent completed repeat; a newer different plan must not
    # erase a meaningful trend. Same-time attempts are ambiguous and excluded.
    anchor=next((x for x in entries if x[0] in comparisons),None)
    if anchor is None:
        anchor=next((x for x in entries if comparison_key(x[2],x[3],x[4]) is not None),None)
    key=comparison_key(anchor[2],anchor[3],anchor[4]) if anchor else None
    if key is None:return []
    group=[x for x in entries if comparison_key(x[2],x[3],x[4])==key]
    times=Counter(x[1] for x in group)
    return sorted((x for x in group if times[x[1]]==1),key=lambda x:x[1])[-6:]

def trajectory(group):
    # Same chart structure as Stitch, fixed 0–100 scale. No extrapolated dots.
    parts=['<svg id="archive-trajectory" viewBox="0 0 680 160" class="w-full archive-chart-svg" role="img" aria-label="Reference coverage for matching completed sessions">']
    for value in (100,75,50,25,0):
        y=125-value
        parts.append(f'<line x1="45" x2="645" y1="{y}" y2="{y}" stroke="#D8DFEC" stroke-dasharray="4 4"/><text x="10" y="{y+4}" fill="#4B5563" font-size="11">{value}</text>')
    pts=[]
    for i,(sid,date,_,state,_) in enumerate(group):
        val=guest.score_for(state)["value"]
        if val is None:continue
        x=345 if len(group)==1 else 60+i*560/max(1,len(group)-1)
        pts.append((sid,date,val,x,125-val))
    if len(pts)>=2:
        coords=" ".join(f"{x:.1f},{y:.1f}" for _,_,_,x,y in pts)
        parts.append(f'<polyline fill="none" stroke="#1E40AF" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="{coords}"/>')
    for sid,date,val,x,y in pts:
        label=date.strftime("%b %d")
        parts.append(f'<a href="/guest/report/{e(sid)}" aria-label="{e(label)}: {val} / 100"><circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="#006A61" stroke="#fff" stroke-width="2"><title>{e(label)}: {val} / 100</title></circle></a><text x="{x:.1f}" y="147" text-anchor="middle" fill="#4B5563" font-size="11">{e(label)} · {val}</text>')
    if not pts:
        parts.append('<text x="345" y="76" text-anchor="middle" fill="#4B5563" font-size="14">No comparable score yet</text>')
    parts.append('</svg>')
    # Text equivalent and link targets remain readable on narrow screens.
    if pts:
        parts.append('<ul class="archive-chart-values" aria-label="Comparable session scores">'+''.join(f'<li><a href="/guest/report/{e(sid)}">{e(date.strftime("%d %b %Y"))} <strong>{val}/100</strong></a></li>' for sid,date,val,_,_ in pts)+'</ul>')
    else:
        parts.append('<p class="text-body-sm text-ink-muted">Complete a scored reference interview to establish your baseline.</p>')
    return ''.join(parts)

def mode_for(state):
    return MODES.get(state.get("duration_seconds"),("other","Other duration"))

def labels_for(state):
    role=state.get("role","Interview practice")
    article=ARTICLES.get(state.get("article",""))
    focus=(article[0]+(" / "+focus_description(state,"") if state.get("focus_tracks") and state["focus_tracks"][0].startswith("article-") else "")) if article else focus_description(state,FOCUSES.get(state.get("focus"),"Practice"))
    return role,focus

def latest_metrics(state):
    if not state:return "Not measured","Not captured","Not captured",None
    obs=observation_data(state)
    pace=f'{obs["pace"]} wpm' if obs["pace"] is not None else "Not measured"
    fillers=f'{obs["fillers"]} tokens' if obs["fillers"] is not None else "Not captured"
    observed=sum(obs["lights"].values())
    camera=f'{observed} observations' if observed else "Not captured"
    return pace,fillers,camera,obs

def archive_content(entries):
    """Entries are already ordered newest-first and scoped to the current user."""
    comparisons=previous_comparisons(entries)
    group=matching_group(entries,comparisons)
    scores=[guest.score_for(x[3])["value"] for x in group]
    scores=[v for v in scores if v is not None]
    base=scores[0] if scores else None
    now=scores[-1] if scores else None
    peak=max(scores) if scores else None
    delta=now-base if len(scores)>=2 else None
    latest=entries[0] if entries else None
    latest_state=latest[3] if latest else None
    pace,fillers,camera,_=latest_metrics(latest_state)
    total=len(entries)
    mode_counts=Counter(mode_for(x[3])[0] for x in entries)
    latest_label=f'{latest_state["role"]} · {LEVELS.get(latest_state.get("level"),"Practice")}' if latest_state else "No saved role yet"
    dates=(f'{entries[-1][1].strftime("%d %b %Y")} – {latest[1].strftime("%d %b %Y")}') if latest else "No saved dates"
    trend_note=("Matching "+labels_for(group[-1][3])[0]+" · "+mode_for(group[-1][3])[1]+". Same completed reference plan and rubric only.") if group else "Score movement is shown only for matching, completed reference plans."
    growth_note=f'From {base}/100 to {now}/100 across {len(scores)} matching scored attempts.' if delta is not None else ("Baseline available. Repeat the matching reference plan to measure growth." if scores else "No comparable baseline recorded. Complete a reference interview to begin.")
    card_template=(TEMPLATES/"guest-history-card-exact.html").read_text(encoding="utf8")
    cards=[]
    for i,(sid,date,role_id,state,pending) in enumerate(entries):
        score=guest.score_for(state);val=score["value"]
        fmt,mode=mode_for(state);role,focus=labels_for(state)
        pace_value,filler_value,camera_value,obs=latest_metrics(state)
        checked=sum(p["total"] for p in obs["points"]);matched=sum(p["matched"] for p in obs["points"])
        count=guest.spoken_count(state);planned=len(state.get("questions",[]))
        captured=f'{obs["captured_ms"]/1000:g}s captured' if obs["captured_ms"] else "No capture timing"
        comparison=comparisons.get(sid)
        change=f'{comparison[1]:+d} percentage points vs previous comparable practice ({comparison[0]}/100).' if comparison and comparison[1] else "No change vs previous comparable practice." if comparison else "No comparable previous attempt."
        status="Preliminary coverage" if pending and val is not None else "Review pending" if pending else score["label"] if val is not None else "Not assessed"
        checks=[c for row in state.get("answers",[]) if not row.get("skipped") for c in (row.get("coverage") or {}).get("checks",[])]
        keep=next((c.get("label") for c in checks if c.get("detected") and c.get("label")),None)
        revisit=next((c.get("label") for c in checks if not c.get("detected") and c.get("label")),None)
        feedback= (f"Demonstrated: {keep}. " if keep else "")+(f"Revisit: {revisit}. " if revisit else "")
        if not feedback:feedback="No assessed reference points yet. Review the planned questions. " if val is None else "Open your report to review the saved evidence. "
        retry="/guest/setup?"+urlencode({**retry_fields(state),"role":role_id,"level":state.get("level","entry"),"article":state.get("article",""),"duration":state.get("duration_seconds") or 60,"focus":state.get("focus","balanced"),"tracks":",".join(state.get("focus_tracks",[]))})
        milestone="Latest" if i==0 else "Review pending" if pending else "Saved"
        if group and sid==group[0][0]:milestone="Baseline" if i else "Latest"
        if delta is not None and any(x[0]==sid for x in group) and val==peak and i:milestone="Comparable peak"
        data={
          "FORMAT":fmt,"DURATION":state.get("duration_seconds") or 0,"SEARCH":f"{role} {focus} {mode} {date.strftime('%d %b %Y')} {score_text(val)} {status}",
          "MILESTONE":milestone,"MODE":mode,"LIGHTING_DATA":"yes" if sum(obs["lights"].values()) else "no","CAMERA_BADGE":"Lighting captured" if sum(obs["lights"].values()) else "No lighting data",
          "TITLE":f"{role} · {focus}","META":f"{date.strftime('%d %b %Y, %H:%M')} UTC · {count}/{planned} answers · {captured}",
          "SCORE":val if val is not None else "N/A","SCORE_DATA":val if val is not None else "na","SCORE_UNIT":"/100" if val is not None else "Not assessed",
          "PACE":pace_value,"FILLERS":filler_value,"COVERAGE":f"{matched}/{checked}" if checked else "Not assessed",
          "NOTE":f"{status}. {feedback}{change}","REPORT":f"/guest/report/{sid}","QUICK":f"/guest/score/{sid}?preview=1","RETRY":retry,
        }
        cards.append(fill(card_template,{k:e(v) for k,v in data.items()}))
    values={
      "RUNS_BADGE":f"Workspace Archive · {total} saved runs","LATEST_ROLE":latest_label,"DATE_RANGE":dates,"TOTAL":f"{total} sessions",
      "AVERAGE":score_text(round(sum(scores)/len(scores))) if len(scores)>=2 else "Not comparable yet","PEAK":score_text(peak),
      "LIGHTING":camera,"RING_OFFSET":f"{263.89*(1-abs(delta or 0)/100):.2f}","GROWTH":f"{delta:+d}" if delta is not None else "N/A",
      "GROWTH_DATA":f"{delta:+d}" if delta is not None else "na","RING_UNIT":"pts" if delta is not None else "No trend",
      "GROWTH_NOTE":growth_note,"BASE":base if base is not None else "N/A","GROUP_PEAK":peak if peak is not None else "N/A","NOW":now if now is not None else "N/A",
      "TREND_NOTE":trend_note,"PACE":pace,"FILLERS":fillers,"CAMERA":camera,"PACE_BADGE":"Unavailable" if pace=="Not measured" else "Estimated","FILLER_BADGE":"Unavailable" if fillers=="Not captured" else "Recorded","CAMERA_STATUS":"Unavailable" if camera=="Not captured" else "Observation","TOTAL_COUNT":total,"FULL_COUNT":mode_counts["full"],"QUICK_COUNT":mode_counts["quick"],"DRILL_COUNT":mode_counts["drill"],
      "REPEAT_COUNT":len(comparisons),"EMPTY_TITLE":"No matching sessions found" if entries else "No saved practice yet",
      "EMPTY_COPY":"Try clearing your search query or switching back to All Sessions." if entries else "Complete an interview and save your report to begin your archive.",
    }
    values={k:e(v) for k,v in values.items()}
    values.update(CHART=trajectory(group),CARDS="".join(cards),EMPTY_HIDDEN='hidden' if entries else '',
                  LATEST_LINK=f'<a href="/guest/report/{e(latest[0])}">Latest Full Report</a>' if latest else "")
    markup=fill((TEMPLATES/"guest-history-exact.html").read_text(encoding="utf8"),values)
    return '<link rel="stylesheet" href="/v2-static/stitch-history-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-history.css?v=4">'+markup+'<script src="/v2-static/stitch-history.js?v=1" defer></script>'
