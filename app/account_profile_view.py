"""Authenticated My Profile, original source markup, separate from shared preview."""
from urllib.parse import urlsplit
import re
from app.modules.auth.workspace_router import workspace_payload
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill
from app.modules.interviews.guest_archive import trajectory,latest_metrics
from app.modules.interviews.guest_content import LEVELS,GUEST_ROLE_NAMES
from app.modules.interviews import guest
from app.db.models import Category
from app.public_exact import render_exact_public
from app.profile_source_ui import e,stats,row,track_cards,highlights,compact_rows,profile_chart_views
from app.profile_owner_social_icons import SOCIAL_ICONS

def safe_url(value):
    try:
        p=urlsplit(value);return value if p.scheme=="https" and p.hostname and not p.username and not p.password else ""
    except (ValueError,TypeError):return ""

def render_owner_profile(db,user,entries,media=None,avatar_url=''):
    p=workspace_payload(db,user,media);role=db.get(Category,p["target_role_id"]) if p["target_role_id"] else None;role_name=GUEST_ROLE_NAMES.get(role.slug,role.name) if role else "Not set"
    v,group,state=stats(entries);pace,fillers,camera,_=latest_metrics(state)
    initials="".join(x[0].upper() for x in user.name.split()[:2]) or "IC"
    avatar=(f'<span class="ic-owner-avatar-slot" data-private-avatar-url="{e(avatar_url)}" data-private-avatar-present="{str(p["has_avatar"]).lower()}"><span class="public-initials" data-profile-initials>{e(initials)}</span></span>')
    socials=[]
    for label,key in (("LinkedIn","linkedin"),("GitHub","github"),("Portfolio","portfolio")):
        url=safe_url(p[key]);
        if url:socials.append(f'<a class="source-social" href="{e(url)}" rel="noopener noreferrer" target="_blank">{SOCIAL_ICONS[label]}{e(label)}</a>')
    x=p["twitter"].lstrip("@")
    if re.fullmatch(r"[A-Za-z0-9_]{1,15}",x):socials.append(f'<a class="source-social" href="https://x.com/{e(x)}" rel="noopener noreferrer" target="_blank">{SOCIAL_ICONS["X"]}@{e(x)}</a>')
    v.update(NAME=p["name"],HANDLE="@"+p["handle"] if p["handle"] else "Username not set",HEADLINE=p["headline"] or "Add a professional headline in Settings.",BIO=p["bio"] or "No biography added.",LOCATION=p["location"] or "Location not set",ROLE=role_name,LEVEL=LEVELS.get(p["level"],"Not set"),DOMAINS=p["domains"] or "Not set",CADENCE=f'{p["weekly_goal"]} sessions / week' if p["weekly_goal"] else "Not set",VISIBILITY="Public sharing on" if p["public_enabled"] else "Private profile",COVER="/api/v1/auth/workspace-image/cover" if p["has_cover"] else "/v2-static/profile-stitch-cover.webp",PREP_TITLE="Currently Preparing For",PREP_SUBTITLE="Your saved career preferences and practice focus.",PREP_BADGE="Your track",COMPLETED_SUBTITLE="Your actual completed interviews.",METRIC_ONE=v["CAPTURED"],METRIC_ONE_TITLE="Content & Structure",METRIC_ONE_NOTE="Answers captured in the latest scored practice.",METRIC_TWO=pace,METRIC_TWO_TITLE="Confidence & Delivery",METRIC_TWO_NOTE="Measured pace only; confidence is not inferred.",METRIC_THREE=camera,METRIC_THREE_TITLE="Expression & Camera",METRIC_THREE_NOTE="Lighting observations; facial expressions are not inferred.",METRIC_FOUR=v["COVERAGE"],METRIC_FOUR_TITLE="Accuracy Grounding",METRIC_FOUR_NOTE="Question-specific reference coverage, not a hiring score.",BENCH_ONE_LABEL="Speaking Pace",BENCH_ONE=pace,BENCH_ONE_BADGE="Observed",BENCH_TWO_LABEL="Filler words",BENCH_TWO=fillers,BENCH_TWO_BADGE="Captured",BENCH_THREE_LABEL="Camera lighting",BENCH_THREE=camera,BENCH_THREE_BADGE="On-device",ACTIVITY_TITLE="Interview Session Highlights",ACTIVITY_SUBTITLE="Latest 3 completed sessions. View all in Interview History.")
    values={k:e(x) for k,x in v.items()};values.update(AVATAR=avatar,SOCIALS='<div class="source-socials">'+''.join(socials)+'</div>' if socials else '<p class="text-body-sm text-ink-muted">No links added.</p>',PRIVATE_EMAIL='<p class="text-body-sm text-ink-muted">'+e(p["email"])+'</p>',OWNER_ACTIONS='<div class="source-socials"><a class="source-action primary" href="/settings#profile-editor">Edit Profile</a><a class="source-action" href="/profile/public-preview">Public preview</a><a class="source-action" href="/guest/history">Interview history</a></div>',PREP_ROWS=compact_rows(entries,True,p["prep_focus"],p["weekly_goal"]),TRACKS=track_cards(entries),HIGHLIGHTS=highlights(entries,True),TRAJECTORY=profile_chart_views(group,True),ACTIVITY_ACTION='<a class="source-action" href="/guest/history">View all history &rarr;</a>')
    out=render_exact_public("/profile/me","My Profile","owner-profile",fill(template("stitch-owner-profile-source.html"),values),'<link rel="stylesheet" href="/v2-static/stitch-candidate-exact-source.css?v=2"><link rel="stylesheet" href="/v2-static/stitch-candidate-source-polish.css?v=4">','<script src="/v2-static/profile-chart-tabs.js?v=1" defer></script>',allowed=False);out.headers["X-Robots-Tag"]="noindex,nofollow,noarchive";return out
