"""Display data for the original Stitch profile. Only scoped entries are accepted."""
from collections import Counter
from html import escape
from app.modules.interviews import guest
from app.modules.interviews.guest_archive import matching_group,labels_for,mode_for
from app.modules.interviews.guest_progress import previous_comparisons

def e(value):return escape(str(value),quote=True)

def stats(entries):
    group=matching_group(entries,previous_comparisons(entries));scores=[guest.score_for(x[3])["value"] for x in group];scores=[x for x in scores if x is not None]
    latest=next((x for x in entries if guest.score_for(x[3])["value"] is not None),None);state=latest[3] if latest else (entries[0][3] if entries else None)
    val=guest.score_for(state)["value"] if state else None;peak=max(scores) if scores else None;base=scores[0] if scores else None
    captured=guest.spoken_count(state) if state else 0;planned=len(state.get("questions",[])) if state else 0
    txt=lambda x: f"{x} / 100" if x is not None else "N/A"
    values={"RUNS":f"{len(entries)} session"+("s" if len(entries)!=1 else ""),"PEAK":txt(peak),"BASE_NUM":base if base is not None else "N/A","PEAK_NUM":peak if peak is not None else "N/A","LATEST":val if val is not None else "N/A","GROWTH":f"{scores[-1]-scores[0]:+d} pts" if len(scores)>1 else "N/A","CAPTURED":f"{captured}/{planned}" if planned else "N/A","COVERAGE":txt(val),"RING_OFFSET":round(263.89*(1-(val or 0)/100),2),"RING_OPACITY":1 if val else 0,"SCORE_NOTE":latest[1].strftime("Reference checks from %d %b %Y.") if latest else "No assessed reference score yet."}
    return values,group,state

def row(label,value,badge="",sub=""):
    return f'<div class="source-prep-row rounded-xl bg-canvas border border-border-hairline p-3.5 flex flex-col gap-2"><div class="flex items-center justify-between gap-2"><span class="font-body text-label-md text-ink">{e(label)}</span><span class="px-2.5 py-0.5 rounded-full bg-cobalt-soft text-cobalt font-mono text-mono-sm">{e(badge)}</span></div><p class="font-body text-body-sm text-ink-muted">{e(value)}</p></div>'

def compact_rows(entries,owner=False,focus="",weekly_goal=0):
    rows=[]
    def build(title,detail,value=None,accent="teal"):
        bar=(f'<progress class="source-focus-bar {accent}" value="{value}" max="100" aria-label="{e(title)}: {value} percent"></progress>' if value is not None else "")
        metric=f'<span class="font-mono text-mono-sm text-{accent} font-semibold">{value}%</span>' if value is not None else ""
        return f'<div class="p-3.5 flex flex-col gap-2 source-focus-row"><div class="flex items-center justify-between gap-2"><span class="font-body text-label-md text-ink">{e(title)}</span>{metric}</div><p class="font-body text-body-sm text-ink-muted">{e(detail)}</p>{bar}</div>'
    if owner and focus:rows.append(build("Preparation focus",focus))
    if owner and weekly_goal:
        from datetime import datetime,timezone,timedelta
        start=datetime.now(timezone.utc).date()-timedelta(days=6)
        count=sum(x[1].date()>=start for x in entries);rows.append(build("Weekly practice goal",f"{count} of {weekly_goal} in the past 7 days",min(100,round(100*count/weekly_goal)),"cobalt"))
    seen=set()
    for _,_,_,state,_ in entries:
        role,label=labels_for(state);key=(role,label);score=guest.score_for(state)["value"]
        if score is not None and key not in seen:
            rows.append(build(role+" - "+label,"Latest measured reference coverage",score));seen.add(key)
        if len(rows)>=3:break
    return "".join(rows) or build("No measured practice yet","Complete a reference-scored session to see progress here.")

def track_cards(entries):
    by_role={}
    for x in entries:by_role.setdefault(labels_for(x[3])[0],[]).append(x)
    cards=[]
    for role,rows in by_role.items():
        _,date,_,state,_=rows[0];score=guest.score_for(state)["value"];focus=labels_for(state)[1]
        cards.append(f'<article class="source-track-compact p-4 flex items-center justify-between gap-4"><div class="flex items-start gap-3 min-w-0"><svg class="profile-source-icon text-lg text-teal shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><use href="/v2-static/ic-lucide-icons.svg?v=20261225-1#circle-check"/></svg><div class="min-w-0"><strong class="font-heading text-label-md text-ink block">{e(role)}</strong><span class="font-body text-body-sm text-ink-muted block mt-0.5">{e(focus)} &middot; {len(rows)} runs</span></div></div><span class="px-2.5 py-1 rounded-lg bg-teal-soft text-teal font-mono text-mono-sm font-bold tabular-nums shrink-0">{e(str(score)+" / 100" if score is not None else "Not assessed")}</span></article>')
    return ''.join(cards) or '<p class="public-empty">No completed interviews yet.</p>'

def highlights(entries,owner=False):
    cards=[]
    for sid,date,_,st,_ in entries[:3 if owner else 30]:
        role,focus=labels_for(st);score=guest.score_for(st)["value"];count=guest.spoken_count(st);planned=len(st.get("questions",[]))
        tail=f'<a class="text-cobalt source-link" href="/guest/report/{e(sid)}">Full report &rarr;</a>' if owner else '<span>Selected summary</span>'
        cards.append(f'<article class="public-highlight rounded-xl bg-canvas border border-border-hairline p-5 flex flex-col gap-3"><div class="flex items-center justify-between gap-2"><span class="px-2.5 py-0.5 rounded-full bg-cobalt-soft text-cobalt font-body text-label-sm">{e(mode_for(st)[1])}</span><strong class="font-mono text-h3 font-bold text-teal">{e(str(score)+"/100" if score is not None else "N/A")}</strong></div><h3 class="font-heading text-label-md text-ink">{e(role)}</h3><p class="font-body text-body-sm text-ink-muted">{e(focus)} &middot; {count}/{planned} answers captured.</p><div class="pt-2 border-t border-border-hairline flex items-center justify-between gap-2 font-mono text-mono-sm text-ink-muted"><time>{e(date.strftime("%d %b %Y"))}</time>{tail}</div></article>')
    return ''.join(cards) or '<p class="public-empty">No selected completed sessions yet.</p>'

def public_chart(group):
    # No owner-only report links, identifiers or private transcript values.
    pts=[(x[1],guest.score_for(x[3])["value"]) for x in group];pts=[(d,v) for d,v in pts if v is not None]
    if not pts:return '<p class="public-empty">No comparable shared scores yet.</p>'
    s=['<svg viewBox="0 0 680 160" class="archive-chart-svg" role="img" aria-label="Comparable selected reference scores">']
    for yval in (0,25,50,75,100):
        y=125-yval;s.append(f'<line x1="45" x2="645" y1="{y}" y2="{y}" stroke="#d8dfec" stroke-dasharray="4 4"/><text x="10" y="{y+4}" fill="#475569" font-size="11">{yval}</text>')
    coords=[(345 if len(pts)==1 else 60+i*560/(len(pts)-1),125-v) for i,(d,v) in enumerate(pts)]
    if len(coords)>1:s.append('<polyline fill="none" stroke="#1e40af" stroke-width="3" points="'+' '.join(f"{x:.2f},{y:.2f}" for x,y in coords)+'"/>')
    for (d,v),(x,y) in zip(pts,coords):s.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="#006a61" stroke="white" stroke-width="2"/><text x="{x:.2f}" y="146" text-anchor="middle" fill="#475569" font-size="11">{e(d.strftime("%b %d"))} &middot; {v}</text>')
    s.append('</svg><ul class="archive-chart-values">'+''.join(f'<li>{e(d.strftime("%d %b %Y"))}: <strong>{v}/100</strong></li>' for d,v in pts)+'</ul>');return ''.join(s)


def profile_chart_views(group,owner=False):
    from app.modules.interviews.guest_archive import trajectory
    pts=[(x[1],guest.score_for(x[3])["value"]) for x in group];pts=[(d,v) for d,v in pts if v is not None]
    def bars(delta=False):
        if not pts or delta and len(pts)<2:
            return '<p class="public-empty">'+("Repeat a matching scored interview to calculate change." if delta else "No comparable scored interviews yet.")+'</p>'
        vals=[v-pts[0][1] if delta else v for _,v in pts];levels=[-100,-50,0,50,100] if delta else [0,25,50,75,100];base_y=75 if delta else 125
        y=lambda v:75-v*.5 if delta else 125-v
        title="Change from baseline in reference percentage points" if delta else "Reference coverage by comparable interview"
        svg=[f'<svg viewBox="0 0 680 160" role="img" aria-label="{title}" class="archive-chart-svg">']
        for tick in levels:
            yy=y(tick);stroke="#94a3b8" if tick==0 else "#d8dfec";svg.append(f'<line x1="50" x2="645" y1="{yy:.2f}" y2="{yy:.2f}" stroke="{stroke}" stroke-dasharray="4 4"/><text x="7" y="{yy+4:.2f}" fill="#475569" font-size="11">{tick:+d}</text>' if delta else f'<line x1="45" x2="645" y1="{yy:.2f}" y2="{yy:.2f}" stroke="{stroke}" stroke-dasharray="4 4"/><text x="10" y="{yy+4:.2f}" fill="#475569" font-size="11">{tick}</text>')
        for i,((date,_),v) in enumerate(zip(pts,vals)):
            x=345 if len(vals)==1 else 85+i*525/max(1,len(vals)-1);yy=y(v);top=min(yy,base_y);h=abs(base_y-yy);color="#006a61" if not delta or v>=0 else "#ba1a1a";label=f"{v:+d}" if delta else str(v);ty=max(13,top-5) if v>=0 else min(141,yy+13)
            if h:svg.append(f'<rect x="{x-27:.2f}" y="{top:.2f}" width="54" height="{h:.2f}" rx="4" fill="{color}"><title>{e(date.strftime("%b %d"))}: {label}</title></rect>')
            else:svg.append(f'<circle cx="{x:.2f}" cy="{base_y}" r="3.5" fill="{color}"/>')
            svg.append(f'<text x="{x:.2f}" y="{ty:.2f}" text-anchor="middle" fill="#334155" font-size="12" font-weight="600">{label}</text><text x="{x:.2f}" y="153" text-anchor="middle" fill="#475569" font-size="10">{e(date.strftime("%b %d"))}</text>')
        svg.append('</svg><ul class="archive-chart-values">'+''.join(f'<li>{e(date.strftime("%d %b %Y"))}: <strong>{v:+d} pts</strong></li>' if delta else f'<li>{e(date.strftime("%d %b %Y"))}: <strong>{v}/100</strong></li>' for (date,_),v in zip(pts,vals))+'</ul>');return ''.join(svg)
    views=[("line","Progression",trajectory(group) if owner else public_chart(group)),("bars","Score Bars",bars()),("change","Change from Baseline",bars(True))]
    buttons=[];panels=[]
    for index,(key,label,content) in enumerate(views):
        selected=index==0;buttons.append(f'<button type="button" id="profile-chart-tab-{key}" role="tab" aria-selected="{str(selected).lower()}" aria-controls="profile-chart-panel-{key}" tabindex="{0 if selected else -1}">{label}</button>');panels.append(f'<div role="tabpanel" id="profile-chart-panel-{key}" aria-labelledby="profile-chart-tab-{key}"{ " hidden" if not selected else ""}>{content}</div>')
    return '<div class="source-profile-chart"><div class="source-graph-tabs" role="tablist" aria-label="Reference score charts">'+''.join(buttons)+'</div>'+''.join(panels)+'</div>'
