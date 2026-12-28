"""IC-17 topic setup, selected from published lessons and owned report history."""
from html import escape
from sqlalchemy import select
from app.db.models import InterviewSession
from app.modules.learning.lessons import LESSONS
from app.modules.learning.catalog import BY_SLUG
from app.modules.learning.router import page, ROOT
from app.modules.evaluation.reference import load_report
from .router import plan

def topic_setup(db,user,topic,track):
    groups={}
    for key in LESSONS:
        groups.setdefault(key.split("/")[0],[]).append(key)
    if not topic:
        group=track if track in groups else "software-engineering"
        topic="software-engineering/encapsulation" if group=="software-engineering" else groups[group][0]
    group=topic.split("/")[0]
    title=LESSONS[topic]["title"]
    def option(value,label,chosen):
        return f'<option value="{escape(value,quote=True)}"{" selected" if chosen else ""}>{escape(label)}</option>'
    tracks="".join(option(key,BY_SLUG[key].name,key==group) for key in groups)
    topics="".join(option(key,LESSONS[key]["title"],key==topic) for key in groups[group])
    rows= db.scalars(select(InterviewSession).where(InterviewSession.user_id==user.id,
                    InterviewSession.practice_plan.is_not(None),
                    InterviewSession.status.in_(("submitted","completed"))).order_by(InterviewSession.id.desc())).all()
    attempts=0; scores=[]; covered=set(); recent=[]
    for session in rows:
        key=plan(session).get("topic")
        if key not in LESSONS:continue
        if key.startswith(group+"/"):covered.add(key)
        if key==topic:attempts+=1
        if key==topic or len(recent)<3:
            report=load_report(db,session)
            score=report["score"] if report else None
            if key==topic and score is not None:scores.append(score)
            if len(recent)<3:
                recent.append(f'<div class="topic-history-row"><div><strong>{escape(LESSONS[key]["title"])} · {escape(session.level.title())}</strong><small>{session.created_at:%b %d, %Y} · Saved report</small></div><aside><b>{str(score)+"/100" if score is not None else "Not scored"}</b><a href="/topic-interview/reports/{session.id}">View report</a></aside></div>')
    total=len(groups[group]); done=len(covered)
    return page("topic-setup.html",dict(TOPIC=escape(topic,quote=True),TITLE=escape(title),TRACK_NAME=escape(BY_SLUG[group].name.upper()),
        GUIDE=f"/v2-static/public-guides/{escape(topic,quote=True)}.html",TRACK_OPTIONS=tracks,TOPIC_OPTIONS=topics,
        BEST=f"{max(scores)}/100" if scores else "Not scored",ATTEMPTS=str(attempts),TRACK_DONE=str(done),
        TRACK_TOTAL=str(total),TRACK_PCT=str(round(100*done/total)),HISTORY="".join(recent) or '<div class="topic-history-row">No completed topic interviews yet.</div>',
        CHECKS=(ROOT/"preflight.html").read_text(encoding="utf8")))
