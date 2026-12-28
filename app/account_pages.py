"""Connected account workspace: owner-only profile and settings from Stitch."""
from html import escape
from datetime import datetime
from sqlalchemy import select
from fastapi.responses import RedirectResponse
from app.db.models import InterviewSession, CandidatePreference, GuestInterview
from app.modules.auth.service import resolve_session
from app.modules.auth.security import scoped_avatar_url
from app.modules.auth.workspace_router import workspace_payload, sessions_payload
from app.modules.interviews.guest_content import LEVELS
from app.modules.interviews.guest_routes import template,page,roles,options
from app.modules.interviews.guest_archive import matching_group, latest_metrics, score_text
from app.modules.interviews.guest_progress import previous_comparisons
from app.modules.interviews import guest
from app.modules.interviews.history import fill

def e(value):return escape(str(value),quote=True)

def avatar_slot(name,has_avatar,large,avatar_url):
    initials="".join(word[0].upper() for word in name.split()[:2]) or "IC"
    return (f'<span class="profile-avatar-slot {"profile-avatar-large" if large else "profile-avatar-small"}" data-avatar-slot data-private-avatar-url="{e(avatar_url)}" data-private-avatar-present="{str(has_avatar).lower()}">'
            f'<span data-profile-initials>{e(initials)}</span></span>')

def session_rows(sessions):
    result=[]
    for row in sessions:
        date=datetime.fromisoformat(row["expires_at"].replace("Z","+00:00")).strftime("%d %b %Y, %H:%M UTC")
        title="Current browser session" if row["current"] else "Other signed-in session"
        action='<span class="profile-state teal">Current</span>' if row["current"] else f'<button type="button" class="profile-secondary" data-revoke-session="{row["id"]}">Revoke</button>'
        result.append(f'<article class="profile-session-row" data-session-row="{row["id"]}"><span class="profile-session-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><use href="/v2-static/ic-lucide-icons.svg?v=20261225-1#layout-dashboard"/></svg></span><div><strong>{e(title)}</strong><span>Expires {e(date)}</span></div>{action}</article>')
    return "".join(result) or '<p class="text-body-sm text-ink-muted">No active sessions found.</p>'

def account_page(request,kind):
    with request.app.state.session_factory() as db:
        user=resolve_session(db,request.cookies.get("ic_session",""))
        if user is None:
            return RedirectResponse("/login?view=profile" if kind=="profile" else "/login",status_code=303)
        p=workspace_payload(db,user,getattr(request.app.state,"workspace_media",None));sessions=sessions_payload(db,user,request)["sessions"]
        entries=[(x.id,x.created_at,x.category_id,guest.state_of(x),guest.pending(x)) for x in db.scalars(select(GuestInterview).join(
           InterviewSession,GuestInterview.claimed_session_id==InterviewSession.id).where(InterviewSession.user_id==user.id).order_by(GuestInterview.created_at.desc())).all()]
        group=matching_group(entries,previous_comparisons(entries))
        scores=[guest.score_for(x[3])["value"] for x in group]
        scores=[v for v in scores if v is not None]
        growth=f"{scores[-1]-scores[0]:+d} pts" if len(scores)>=2 else "N/A"
        assessed=next((guest.score_for(x[3])["value"] for x in entries if not x[4] and guest.score_for(x[3])["value"] is not None),None)
        recent=entries[0][3] if entries else None
        pace,_,camera,_=latest_metrics(recent)
        job_roles=roles(db)
        role_label=next((x.name for x in job_roles if x.id==p["target_role_id"]),"No target role")
        level=LEVELS.get(p["level"],"No level selected")
        role_options=options([("","No target role selected"),*((str(x.id),x.name) for x in job_roles)],str(p["target_role_id"] or ""))
        level_options=options([("","No experience preference"),*LEVELS.items()],p["level"] or "")
        goal_options=options([("0","No weekly goal"),*((str(i),f"{i} practice session{'s' if i!=1 else ''} / week") for i in range(1,15))],str(p["weekly_goal"]))
        values={
            "VISIBILITY_LABEL":"Public Profile" if p["public_enabled"] else "Private Profile","PUBLIC_URL_LABEL":"/u/"+p["handle"] if p["public_enabled"] and p["handle"] else "Private",
            "NAME":user.name,"EMAIL":user.email,"ROLE_LEVEL":f"{role_label} · {level}","MEMBER_SINCE":"Member since "+user.created_at.strftime("%b %Y"),
            "HANDLE_BADGE":"@"+p["handle"] if p["handle"] else "No handle yet","RUNS":f"{len(entries)} sessions","LATEST_SCORE":score_text(assessed),"GROWTH":growth,"CAMERA_DATA":camera,
            "GOAL":f'{p["weekly_goal"]} sessions / week' if p["weekly_goal"] else "Not set","HISTORY_LABEL":f'All {len(entries)} runs',
            "HANDLE":p["handle"],"HEADLINE":p["headline"],"LOCATION":p["location"],"BIO":p["bio"],"LINKEDIN":p["linkedin"],"GITHUB":p["github"],"PORTFOLIO":p["portfolio"],"TWITTER":p["twitter"],"DOMAINS":p["domains"],"PREP_FOCUS":p["prep_focus"],
            "COVER_URL":"/api/v1/auth/workspace-image/cover" if p["has_cover"] else "/v2-static/profile-stitch-cover.webp",
            "PACE":pace,"PACE_BADGE":"Estimated" if pace!="Not measured" else "Not measured",
            "MODE_DRILL":str(p["duration"]==60).lower(),"MODE_QUICK":str(p["duration"]==300).lower(),"MODE_FULL":str(p["duration"]==900).lower(),"SESSION_COUNT":len(sessions),
        }
        values={k:e(v) for k,v in values.items()}
        avatar_url=scoped_avatar_url(request.cookies.get("ic_session",""))
        values.update(HERO_AVATAR=avatar_slot(user.name,p["has_avatar"],True,avatar_url),SMALL_AVATAR=avatar_slot(user.name,p["has_avatar"],False,avatar_url),
                      REMOVE_AVATAR_HIDDEN="" if p["has_avatar"] else "hidden",REMOVE_COVER_HIDDEN="" if p["has_cover"] else "hidden",
                      ROLE_OPTIONS=role_options,LEVEL_OPTIONS=level_options,GOAL_OPTIONS=goal_options,
                      SESSION_ROWS=session_rows(sessions),SIGNOUT_OTHERS_DISABLED="" if len(sessions)>1 else "disabled")
    content=('<link rel="stylesheet" href="/v2-static/stitch-profile-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-profile.css?v=5">'+
              fill(template("guest-profile-exact.html"),values)+'<script src="/v2-static/stitch-profile.js?v=3" defer></script><script src="/v2-static/stitch-profile-sharing.js?v=20261227-compact" defer></script>')
    return page("/"+kind,"My Profile & Settings",content)
