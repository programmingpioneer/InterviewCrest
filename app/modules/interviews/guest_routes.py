"""Connected guest practice routes. Public articles share the same editorial source."""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
import re
from html import escape
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update, or_

from app.db.models import Category, GuestInterview, InterviewSession, utcnow
from app.integrations.guest_agents import configured_agents, owner_scope
from app.seo import metadata
from app.core.beta_access import register_beta, gate_for, agent_allowed, session_allowed, BetaAccessRequired
from app.core.guest_trial import configure_guest_trial
from . import guest, adaptive_turn
from .custom_role import retry_fields
from .guest_content import ARTICLES, ARTICLE_FOCUSES, FOCUSES, GUEST_ROLE_NAMES, LEVELS, fallback_questions, article_meta, resolve_curated_slug
from .history import fill
from .guest_focus_tracks import FOCUS_TRACKS, families, focus_description, focus_catalog
from .guest_blueprint import COUNTS, prepared_blueprint, preparation_receipt, reorder_plan, choose_prepared_opening

router = APIRouter()
articles_router = APIRouter()
TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
ROLE_SLUGS = tuple(GUEST_ROLE_NAMES)


def template(filename):
    return (TEMPLATES / filename).read_text(encoding="utf-8")


def page(path, title, content, *, public=False, article=False, studio=False):
    if not studio:
        content = '<main id="main">' + content + '</main>'
    return HTMLResponse(fill(template("guest-base.html"), {
        "TITLE": escape(title), "CONTENT": content, "STYLE": "guest studio" if studio else "guest",
        "META": metadata(path, title, allowed=public, article=article),
    }), headers={"Cache-Control": "no-store"})


def article_cards():
    return "".join(
        f'<article class="g-card"><div class="g-symbol" aria-hidden="true"><svg><use href="/v2-static/guide-icons.svg#book-open"/></svg></div>'
        f'<h3>{escape(article[0])}</h3><p>{escape(article[1])}</p>'
        f'<a class="g-text" href="/articles/{slug}">Read article <span aria-hidden="true">→</span></a></article>'
        for slug, article in ARTICLES.items() if slug in {"common-mistakes", "clear-wording", "improve-your-answer"}
    )


def catalog_cards():
    cards = []
    for number, (slug, article) in enumerate(ARTICLES.items(), 1):
        meta = article_meta(slug)
        cards.append(
            f'<article class="article-card rounded-xl border border-light-outline-variant bg-light-surface p-gutter-lg shadow-sm hover:border-royal-blue/60 transition-colors flex flex-col justify-between gap-gutter-md" data-cat="{meta["key"]}">'
            '<div class="flex flex-col gap-gutter-sm"><div class="flex flex-wrap items-center justify-between gap-gutter-xs">'
            f'<span class="px-2.5 py-0.5 rounded bg-light-surface-container text-light-primary font-label text-label-sm">{escape(meta["category"])}</span>'
            f'<span class="font-mono text-mono-sm text-light-on-surface-variant">{meta["minutes"]} min read</span></div>'
            f'<h2 class="font-title text-title-lg text-light-on-surface"><a class="hover:text-royal-blue" href="/articles/{slug}">{number}. {escape(article[0])}</a></h2>'
            f'<p class="font-body text-body-sm text-light-on-surface-variant leading-relaxed">{escape(article[1])}</p></div>'
            '<div class="pt-gutter-sm border-t border-light-outline-variant flex items-center justify-between gap-gutter-sm">'
            f'<span class="font-mono text-mono-sm text-light-on-surface-variant">{escape(meta["level"])}</span>'
            f'<a class="inline-flex items-center gap-1 font-label text-label-md text-light-primary hover:underline" href="/articles/{slug}">Read Topic <span aria-hidden="true">&rarr;</span></a></div></article>'
        )
    return "".join(cards)


def reader_topics(current):
    groups = {}
    for number, (slug, article) in enumerate(ARTICLES.items(), 1):
        meta = article_meta(slug)
        groups.setdefault(meta["category"], []).append((number,slug,article[0],meta["minutes"]))
    sections = []
    for category, rows in groups.items():
        links = []
        for number, slug, title, minutes in rows:
            marker = ' aria-current="page"' if slug == current else ''
            links.append(f'<a class="ic-reader-topic-link" href="/articles/{slug}"{marker}>'
                         f'<span>{number}. {escape(title)}</span><small>{minutes} min</small></a>')
        sections.append('<div class="ic-topic-group"><div class="ic-topic-group-title">'
                        f'<span>{escape(category)}</span><span>{len(rows)}</span></div>'+''.join(links)+'</div>')
    return "".join(sections)


@articles_router.get("/articles", include_in_schema=False)
def articles(request: Request):
    from app.public_articles import article_directory
    from app.navbar_initial import initial_guest_nav
    return initial_guest_nav(article_directory(),request)


@articles_router.get("/articles/{slug}", include_in_schema=False)
def article(slug: str, request: Request):
    if slug not in ARTICLES:
        raise HTTPException(404, "Article unavailable")
    from app.public_guide_reader import guide_reader
    from app.navbar_initial import initial_guest_nav
    return initial_guest_nav(guide_reader(slug),request)


@articles_router.get("/learning-introduction", include_in_schema=False)
@articles_router.get("/learning", include_in_schema=False)
@articles_router.get("/learning-hub", include_in_schema=False)
@articles_router.get("/learning-hub/{legacy:path}", include_in_schema=False)
@articles_router.get("/saved-topics", include_in_schema=False)
@articles_router.get("/v2-static/public-tracks/{legacy:path}", include_in_schema=False)
@articles_router.get("/v2-static/public-guides/{legacy:path}", include_in_schema=False)
@articles_router.get("/v2-static/public-ic15/{legacy:path}", include_in_schema=False)
def retire_hub(legacy: str = ""):
    return RedirectResponse("/articles", status_code=308)


def roles(db):
    return list(db.scalars(select(Category).where(Category.slug.in_(ROLE_SLUGS)).order_by(Category.name)))


def quick_roles(job_roles):
    preferred = ("software-engineering", "financial-analyst", "civil-engineer", "product-manager", "data-scientist", "data-analyst")
    by_slug = {role.slug: role for role in job_roles}
    return '<div class="g-quick" aria-label="Popular roles">' + "".join(
        f'<button type="button" data-role-pick="{role.id}" aria-pressed="false">{escape(role.name)}</button>'
        for role in (by_slug[slug] for slug in preferred if slug in by_slug)
    ) + '</div>'


def landing_page(job_roles=None):
    job_roles=list(job_roles or [])
    first=next((role for role in job_roles if role.slug=="software-engineering"),job_roles[0] if job_roles else None)
    question=fallback_questions(first.slug,"balanced","")[0]["text"] if first else "Describe a problem you worked on. What did you personally do?"
    role_samples="".join(
        f'<option value="{role.id}" data-question="{escape(fallback_questions(role.slug,"balanced","")[0]["text"],quote=True)}"'
        + (" selected" if role==first else "") + f'>{escape(role.name)}</option>'
        for role in job_roles
    ) or '<option value="">General interview</option>'
    highlights={}
    for key,slug in (("ARTICLE_STAR","star"),("ARTICLE_OPEN","tell-me-about-yourself"),
                     ("ARTICLE_FIT","why-this-role"),("ARTICLE_VIRTUAL","virtual-interview")):
        highlights[key+"_TITLE"]=escape(ARTICLES[slug][0])
        highlights[key+"_DESCRIPTION"]=escape(ARTICLES[slug][1])
        highlights[key+"_MINUTES"]=str(article_meta(slug)["minutes"])
    content=fill(template("stitch-home-content.html"),{
        **highlights,
        "ROLE_SAMPLES":role_samples,
        "SAMPLE_QUESTION":escape(question),
        "SAMPLE_HREF":f"/guest/setup?role={first.id}" if first else "/guest/setup",
        "META":metadata("/", "Free interview practice", allowed=True),
    })
    from app.public_exact import render_exact_public
    return render_exact_public("/", "AI Voice Interview Practice", "home", content, "", '<script src="/v2-static/stitch-home-exact.js?v=20261229-role-preview" defer></script>')


def options(pairs, selected):
    return "".join(
        f'<option value="{escape(str(value), quote=True)}"{" selected" if str(value) == selected else ""}>{escape(label)}</option>'
        for value, label in pairs
    )


_DEFAULT_AGENTS=object()

def register_guest(app,*,guest_agents=_DEFAULT_AGENTS,guest_start_limiter=None):
    from app.core.rate_limit import LocalRateLimiter
    app.state.guest_agents = configured_agents() if guest_agents is _DEFAULT_AGENTS else guest_agents
    app.state.guest_start_limiter = guest_start_limiter if guest_start_limiter is not None else LocalRateLimiter()
    app.state.guest_focus_limiter = LocalRateLimiter()
    app.state.guest_trial=configure_guest_trial(app.state.otp_secret)
    app.include_router(router)
    from .studio_voice_router import router as voice_router
    app.include_router(voice_router)
    from .voice_router import router as cloud_voice_router
    app.include_router(cloud_voice_router)
    app.state.cloud_voice_provider=None
    register_beta(app)
    app.state.studio_voice_provider = None
    app.state.studio_voice_limiter = LocalRateLimiter()
    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        async with original_lifespan(application):
            from .plan_worker import plan_recovery_loop
            task = asyncio.create_task(review_recovery_loop(app))
            plans = asyncio.create_task(plan_recovery_loop(app))
            try:
                yield
            finally:
                if task:
                    task.cancel()
                    plans.cancel()
                    await asyncio.gather(task,plans,return_exceptions=True)
    app.router.lifespan_context = lifespan


@router.get("/guest/setup", include_in_schema=False)
def setup(request: Request, role: str = "", article: str = "", level: str = "", duration: str = "", focus: str = "balanced", tracks: str = ""):
    trial=request.app.state.guest_trial
    trial_used=False
    with request.app.state.session_factory() as db:
        job_roles = roles(db)
        # Stable public slug links resolve only to supported catalogue rows.
        role = next((str(r.id) for r in job_roles if r.slug==role),role)
        # Explicit role/article/repeat links win over the saved profile defaults.
        user=guest.user_for(db,request)
        if trial and not user:
            existing_token=guest.guest_token(request)
            trial_used=(trial.used(db,trial.bucket_id(request))
                        or trial.has_practice(db,guest.digest(existing_token) if existing_token else None))
        if user:
            from app.db.models import CandidatePreference, CandidateWorkspaceProfile
            pref=db.get(CandidatePreference,user.id)
            if pref:
                if not role and article not in ARTICLES and any(r.id==pref.target_role_id for r in job_roles):
                    role=str(pref.target_role_id)
                if not level and pref.level in LEVELS:
                    level=pref.level
            workspace_duration=db.scalar(select(CandidateWorkspaceProfile.duration).where(CandidateWorkspaceProfile.user_id==user.id))
            if workspace_duration and not duration and article not in ARTICLES:
                duration=str(workspace_duration)
    article = article if article in ARTICLES else ""
    title = ARTICLES[article][0] if article else ""
    from .article_interview import article_questions
    article_prompt = article_questions(article)[0]["text"] if article else ""
    if article and not any(str(r.id)==role for r in job_roles):
        preferred="software-engineering" if article in {"caching","bottlenecks","encapsulation"} else "general-hr"
        role=str(next((r.id for r in job_roles if r.slug==preferred),job_roles[0].id if job_roles else ""))
    selected_duration = duration if duration in {"60","300","900"} else ("60" if article else "900")
    selected_slug=next((r.slug for r in job_roles if str(r.id)==role),"general-hr")
    catalog=focus_catalog(selected_slug,article=article)
    allowed={o["id"]:o["family"] for o in catalog["options"]}
    # The browser reloads the custom title catalog after honoring a retry link;
    # retain a known old choice only as a hint, never as an authorization.
    selected_tracks = list(dict.fromkeys(t for t in tracks.split(",") if t in FOCUS_TRACKS))[:1]
    if not selected_tracks:
        selected_tracks=[next((key for key,family in allowed.items() if family==focus),catalog["default_id"])]
    gate=gate_for(request)
    access_notice=""
    if gate and not gate.allowed(request):
        if gate.error=="sign_in_required":
            access_notice='<p id="beta-access-hint" role="status"><a href="/login" class="text-cobalt underline">Sign in</a> to use cloud AI and hosted voice, or continue with reference practice. Separate consent is required.</p>'
        else:
            access_notice='<p id="beta-access-hint" role="status">Optional cloud AI requires an approved beta code. <a href="/beta-access" class="text-cobalt underline">Unlock beta access</a> or continue with reference practice. Unlocking access does not grant AI consent.</p>'
    if trial and not user:
        access_notice += ('<p id="guest-trial-hint" role="status">Your free interview is used. <a href="/login" class="text-cobalt underline">Sign in</a> to start another interview.</p>'
                          if trial_used else '<p id="guest-trial-hint">Try one free interview before signing in.</p>')
    content = fill(template("guest-setup.html"), {
        "SELECTED_TRACKS": escape(",".join(selected_tracks),quote=True),
        "ROLES": "".join(f'<option data-role-slug="{escape(r.slug,quote=True)}" value="{r.id}"{" selected" if str(r.id)==role else ""} data-question="{escape(fallback_questions(r.slug,"balanced","")[0]["text"],quote=True)}">{escape(r.name)}</option>' for r in job_roles),
        "EXACT_QUICK_ROLES": "".join(f'<button type="button" data-role-pick="{r.id}" aria-pressed="false" class="role-chip px-3.5 py-2 rounded-full bg-canvas border border-border-hairline text-ink font-body text-label-sm inline-flex items-center gap-1.5 transition-colors"><span class="material-symbols-outlined text-base text-cobalt" aria-hidden="true">{icon}</span><span>{escape(r.name)}</span></button>' for name,icon in (("Data Analyst","query_stats"),("Software Engineer","code"),("Product Manager","business_center"),("Customer Support","support_agent"),("Financial Analyst","account_balance"),("Medical Officer","medical_services"),("Frontend Developer","design_services")) for r in job_roles if r.name==name),
        "META": metadata("/guest/setup", "Configure your interview", allowed=False),
        "QUICK_ROLES": quick_roles(job_roles),
        "LEVELS": "".join(
            f'<label><input type="radio" name="level" value="{value}"'
            f'{" checked" if value == (level if level in LEVELS else "mid") else ""}><span>{escape(label)}</span></label>'
            for value, label in LEVELS.items()
        ),
        "FOCUSES": options(FOCUSES.items(), focus if focus in FOCUSES else "balanced"),
        "CHECK_QUICK_ONE": "checked" if selected_duration=="60" else "",
        "CHECK_QUICK_FIVE": "checked" if selected_duration=="300" else "",
        "CHECK_FULL": "checked" if selected_duration=="900" else "",
        "FOCUS_NOTE": f'<section id="article-practice-context" data-question="{escape(article_prompt,quote=True)}" class="rounded-xl bg-surface-white border border-border-hairline p-4 flex flex-col gap-1.5"><span class="font-body text-label-sm text-cobalt">Article practice:</span><h2 class="font-heading text-h3 text-ink">{escape(title)}</h2><p class="font-body text-body-sm text-ink-muted">Questions and scoring follow this guide. Your selected role and experience provide practice context.</p></section>' if article else "",
        "ARTICLE": article,
        "BETA_NOTICE": access_notice,
        "AGENT_NOTICE": ('<input type="hidden" name="live" value="yes">'
                         '<label><input type="checkbox" name="cloud_consent" value="yes"> Use cloud AI feedback</label>'
                         '<p>If accepted, the hosted text review sends selected interview title, context, questions and answer text to Groq for questions and feedback. Inference ZDR is enabled; usage metadata is retained. No raw audio or video is sent by this text review. Hosted voice requires separate consent. Limited beta; practise without cloud AI or review the <a href="/privacy" target="_blank" rel="noopener">Privacy Policy</a>.</p>')
        if getattr(request.app.state.guest_agents,"cloud_plan_enabled",False) else
        ('<input type="hidden" name="live" value="yes">'
         '<p>AI feedback is included. Saved answers are reviewed in the background. InterviewCrest does not upload audio or video.</p>')
        if request.app.state.guest_agents else '<p class="g-note">Local reference practice · no live model is configured.</p>',
    })
    from app.navbar_initial import initial_guest_nav
    response = initial_guest_nav(HTMLResponse(content, headers={"Cache-Control": "no-store"}),request)
    guest.ensure_cookie(request, response)
    if trial and not user:trial.ensure_cookie(request,response)
    return response


class FocusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: int = Field(gt=0)
    custom_role: str = Field(default="",max_length=100)
    article: str = Field(default="",max_length=64)


@router.post("/api/v1/guest-interviews/focus-options")
def focus_options(request: Request, data: FocusInput):
    from .custom_role import valid_custom
    if not guest.guest_token(request):
        raise HTTPException(409,"Open setup first to initialize your private practice session.")
    peer=request.client.host if request.client else "local"
    if not request.app.state.guest_focus_limiter.allow(peer,120,60):
        raise HTTPException(429,"Too many focus requests. Try again shortly.")
    custom=data.custom_role.strip()
    if not valid_custom(custom,""):
        raise HTTPException(422,"Enter a safe job title for interview practice.")
    with request.app.state.session_factory() as db:
        category=db.get(Category,data.role)
        if category is None or category.slug not in ROLE_SLUGS or (data.article and data.article not in ARTICLES):
            raise HTTPException(422,"Choose a supported role or article.")
        if custom and (category.slug!="general-hr" or data.article):
            raise HTTPException(422,"Choose General Interview for a custom role without an article.")
        matched=resolve_curated_slug(custom) if custom else None
        if matched and matched!="general-hr":
            resolved=db.scalar(select(Category).where(Category.slug==matched))
            if resolved:return focus_catalog(resolved.slug,"",data.article)
        return focus_catalog(category.slug,custom,data.article)


class StartInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attempt: UUID
    role: int = Field(gt=0)
    level: Literal["student", "entry", "mid", "senior", "lead"]
    focus: Literal["balanced", "technical", "behavioral", "scenario"]
    article: str = Field(default="", max_length=64)
    custom_role: str = Field(default="",max_length=100)
    interview_context: str = Field(default="",max_length=400)
    live: bool = False
    cloud_consent: bool = False
    fast_interview: bool = False
    duration_seconds: Literal[60,300,900] = 60
    focus_tracks: list[str] = Field(default_factory=list,max_length=1)


@router.post("/api/v1/guest-interviews", status_code=201)
def start(request: Request, data: StartInput):
    agent=request.app.state.guest_agents
    cloud_mode=bool(getattr(agent,"cloud_plan_enabled",False))
    if data.live and agent and (not cloud_mode or data.cloud_consent) and not agent_allowed(request,agent):
        raise BetaAccessRequired()
    token = guest.guest_token(request)
    if not token:
        raise HTTPException(409, "Open setup first to initialize your private practice session.")
    peer = request.client.host if request.client else "local"
    identifier = data.attempt.hex
    cloud_mode=bool(getattr(request.app.state.guest_agents,"cloud_plan_enabled",False))
    effective_live = bool(data.live and request.app.state.guest_agents and (not cloud_mode or data.cloud_consent))
    from .custom_role import valid_custom,custom_questions,custom_openings
    custom=data.custom_role.strip();context=data.interview_context.strip()
    if not valid_custom(custom,context):raise HTTPException(422,"Enter a job title and safe, non-confidential interview context.")
    tracks = list(dict.fromkeys(data.focus_tracks))
    if any(len(track)>100 for track in tracks):
        raise HTTPException(422,"Invalid interview focus.")
    def require_same_setup(existing):
        saved = guest.state_of(existing)
        if data.fast_interview != bool(saved.get("fast_interview")) or custom!=saved.get("custom_role","") or context!=saved.get("interview_context","") or tracks != saved.get("focus_tracks", []) or (data.role, data.level, data.focus, data.article, data.duration_seconds, effective_live, data.live) != (
            existing.category_id, saved["level"], saved["focus"], saved["article"], saved.get("duration_seconds"),
            bool(saved.get("live")), saved.get("live_requested", data.live)
        ):
            raise HTTPException(409, "Setup changed. Start a fresh practice session.")
    def existing_result(existing):
        require_same_setup(existing)
        saved=guest.state_of(existing)
        result={"url":f"/guest/studio/{identifier}","preparation":preparation_receipt(saved)}
        if saved.get("plan_job"):
            result.update(plan_status=saved.get("plan_status","ready"),studio_url=result["url"],identifier=identifier)
            if saved.get("plan_status")=="ready":return JSONResponse(result,status_code=200)
        return result
    trial=request.app.state.guest_trial
    trial_key=None
    with request.app.state.session_factory() as db:
        user=guest.user_for(db,request)
        category = db.get(Category, data.role)
        if category is None or category.slug not in ROLE_SLUGS or (data.article and data.article not in ARTICLES):
            raise HTTPException(422, "Choose a supported role and interview focus.")
        if custom and (category.slug!="general-hr" or data.article):raise HTTPException(422,"Choose General Interview for a custom role without an article.")
        matched=resolve_curated_slug(custom) if custom else None
        if matched and matched!="general-hr":
            resolved=db.scalar(select(Category).where(Category.slug==matched))
            if resolved is not None:
                category=resolved
                data=data.model_copy(update={"role":category.id,"custom_role":""})
                custom=""
        if db.get(GuestInterview, identifier):
            return existing_result(guest.owned(db,request,identifier))
        catalog=focus_catalog(category.slug,custom,data.article)
        allowed={o["id"]:o["family"] for o in catalog["options"]}
        if tracks and (tracks[0] not in allowed or allowed[tracks[0]]!=data.focus):
            raise HTTPException(422,"Choose an interview focus relevant to the selected role or article.")
        if trial and not user:
            trial_key=trial.bucket_id(request)
            if not trial_key:
                raise HTTPException(409,"Open Configure again to initialize your free interview.")
            if trial.used(db,trial_key) or trial.has_practice(db,guest.digest(token)):
                if db.get(GuestInterview,identifier):
                    return existing_result(guest.owned(db,request,identifier))
                return JSONResponse({"error":"guest_trial_used"},status_code=401,headers={"Cache-Control":"no-store"})
        if not request.app.state.guest_start_limiter.allow(peer, 12, 3600):
            raise HTTPException(429, "Practice limit reached. Try again later.")
        track=tracks[0] if tracks else ""
        preparation_source="custom-prepared" if custom else "curated-reference"
        opening_variant=0
        cloud_pending=bool(custom and effective_live and getattr(request.app.state.guest_agents,"cloud_plan_enabled",False))
        if custom and effective_live and track and not cloud_pending:
            # A model can choose between two trusted role/focus openings, not invent credentials,
            # assessments or instructions. The short budget includes waiting for the shared model slot.
            from anyio import from_thread
            instructions={"role":custom,"experience":data.level,"focus":FOCUS_TRACKS[track][0],
                          "context":context,"duration_seconds":data.duration_seconds}
            openings=custom_openings(custom,data.level,data.focus,track)
            choice=from_thread.run(choose_prepared_opening,request.app.state.guest_agents,instructions,openings)
            if choice is not None:
                opening_variant=choice
                preparation_source="local-ai-selected"
        now = utcnow()
        guest.purge_expired(db, now)
        from app.modules.interviews.full_interview import build_questions
        from .dialogue import VERSION as DIALOGUE_VERSION, next_variant, vary_questions
        owner_digest=guest.digest(token)
        # Bounded same-owner metadata only; never reuse past answers in prompts.
        previous=db.scalars(select(GuestInterview).where(GuestInterview.owner_digest==owner_digest,GuestInterview.category_id==category.id).order_by(GuestInterview.created_at.desc(),GuestInterview.id.desc()).limit(12))
        variant=next_variant((guest.state_of(item) for item in previous),category.slug,data.level,data.focus,data.duration_seconds,data.article)
        if custom:
            questions=custom_questions(custom,data.level,data.focus,data.duration_seconds,track,opening_variant)
        elif data.duration_seconds==300:
            questions=vary_questions(build_questions(category.slug,data.focus,data.article,data.level),data.level,variant,data.article,300)[:6]
        elif data.article:
            from app.modules.interviews.article_interview import article_questions
            questions=article_questions(data.article,data.duration_seconds==900)
        else:
            questions=build_questions(category.slug,data.focus,"",data.level) if data.duration_seconds==900 else fallback_questions(category.slug,data.focus,"")
            questions=vary_questions(questions,data.level,variant,"",data.duration_seconds)
        if not custom:questions=reorder_plan(questions,track)
        state = {**({"custom_role":custom,"interview_context":context,"plan_version":"custom-coaching-v2"} if custom else {}),"role": custom or category.name, "role_slug": category.slug, "level": data.level, "focus": data.focus, "focus_tracks":tracks, "article": data.article,
                 "article_focus": ARTICLE_FOCUSES[ARTICLES[data.article][5]] if data.article else "",
                 "live": effective_live, "live_requested": data.live, "duration_seconds":data.duration_seconds, "answer_clock":"speech",
                 "questions": questions, "answers": [],
                 "extended_scoring": not custom and (data.duration_seconds==300 or (data.duration_seconds==900 and any(q.get("extended_rule") for q in questions))),
                 "adaptive_quick": data.duration_seconds==300 and not custom,
                 "dialogue_version":DIALOGUE_VERSION,"dialogue_variant":variant,
                 "finished": False}
        # If a typed title resolves to a curated role, preserve private context
        # but never use it to change that role's frozen reference assessment.
        if context and not custom:state["interview_context"]=context
        for question in questions:question.setdefault("kind","core")
        if data.fast_interview:state["fast_interview"]=True
        state["interview_blueprint"]=prepared_blueprint(state,preparation_source)
        if cloud_mode:
            state["cloud_text_consent"]=bool(data.cloud_consent and effective_live)
            state["ai_owner"]="user:"+str(user.id) if user else "guest:"+owner_digest
        gate=gate_for(request)
        if gate and effective_live and gate.requires_agent(request.app.state.guest_agents):
            state["beta_cloud_grant"]=gate.grant(request,identifier)
        if cloud_pending:
            from .plan_worker import new_job
            new_job(state)
        if trial_key:trial.reserve(db,trial_key)
        db.add(GuestInterview(id=identifier, owner_digest=guest.digest(token), category_id=category.id,
                              expires_at=now+timedelta(hours=guest.GUEST_HOURS), state=guest.encoded(state)))
        from sqlalchemy.exc import IntegrityError
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if trial_key and not db.get(GuestInterview,identifier):
                if trial.used(db,trial_key):
                    return JSONResponse({"error":"guest_trial_used"},status_code=401,headers={"Cache-Control":"no-store"})
                raise
            existing=guest.owned(db,request,identifier)
            require_same_setup(existing)
            state=guest.state_of(existing)
    result={"url":f"/guest/studio/{identifier}","preparation":preparation_receipt(state)}
    if state.get("plan_job"):
        result.update(plan_status=state.get("plan_status","ready"),studio_url=result["url"],identifier=identifier)
        if state.get("plan_status")=="pending":
            from .plan_worker import wake_plan_worker
            wake_plan_worker(request.app)
    return result


class PublicPlanQuestion(BaseModel):
    text: str
    source: str
    kind: str


class ReportReviewProgress(BaseModel):
    total: int
    pending: int
    complete: int
    fallback: int
    reference_only: int
    resolved: int
    status: Literal["pending", "partial", "ready", "reference_only"]


class GuestCurrentResponse(BaseModel):
    # Preserve the existing snapshot fields unchanged, including all timer fields.
    model_config = ConfigDict(extra="allow")
    plan_status: Literal["pending", "ready"]
    questions: list[PublicPlanQuestion] | None = None
    fallback: bool
    served_up_to: int
    voice_prefetch_index: int | None = None
    report_review: ReportReviewProgress | None = None


def snapshot(item, state=None):
    state = guest.state_of(item) if state is None else state
    waiting = state["finished"] and guest.pending_count(state) > 0
    count = len(state["answers"])
    data = {"answered": count, "total": guest.turn_count(state), "finished": state["finished"], "waiting": waiting, "reviewing": guest.pending_count(state)}
    data.update({"duration_seconds":state.get("duration_seconds"),"spoken_count":guest.spoken_count(state),
                 **guest.timer_status(state)})
    ready = state.get("plan_status", "ready") == "ready"
    data.update(plan_status="ready" if ready else "pending",
                fallback=bool(state.get("plan_fallback", False)),
                served_up_to=int(state.get("served_up_to", -1)))
    if state.get("fast_interview"):
        data["voice_prefetch_index"]=count+1 if ready and not state["finished"] and guest.stable_voice_slot(state,count+1) else None
    preparing = adaptive_turn.preparing(state)
    if preparing:
        data["question_preparing"] = True
    if ready:
        # Public display data only. Private context, answers and rubric checks
        # are not part of the additive question-list field.
        data["questions"] = [{"text": q["text"], "source": q["source"],
                              "kind": q.get("kind", "core")} for q in (state["questions"][:count] if preparing else state["questions"])]
    if state["finished"]:
        data["report_review"] = guest.report_review_progress(state)
        data["url"] = f"/guest/score/{item.id}"
    elif ready and not waiting and not preparing:
        data["question"] = state["questions"][count]["text"]
        data["source"] = state["questions"][count]["source"]
        data["kind"] = state["questions"][count].get("kind","core")
        data["lead_in"] = guest.interviewer_lead_in(state,count)
        data["article_practice"] = bool(state.get("article"))
    return data


def served_snapshot(db, item):
    """Persist the current display lock before publishing the question.

    CAS serializes the presentation with any worker's concurrent merge.
    Return the exact state that won the lock, not a later, changed question.
    """
    identifier = item.id
    for _ in range(5):
        state = guest.state_of(item)
        if state.get("plan_status")=="pending":
            deadline=guest.parse_review_time((state.get("plan_job") or {}).get("deadline"))
            if deadline and utcnow()>=deadline:
                from .plan_worker import finalize
                finalize(state)
                guest.save_review_state(db,item,state)
                item=db.get(GuestInterview,identifier,populate_existing=True)
                if item is None:raise HTTPException(404,"Practice session unavailable.")
                continue
        if adaptive_turn.expire_if_needed(state):
            if not guest.save_review_state(db,item,state):
                item=db.get(GuestInterview,identifier,populate_existing=True)
                if item is None:raise HTTPException(404,"Practice session unavailable.")
                continue
            item=db.get(GuestInterview,identifier,populate_existing=True)
            if item is None:raise HTTPException(404,"Practice session unavailable.")
            continue
        if adaptive_turn.preparing(state):
            return snapshot(item,state)
        if state.get("plan_status", "ready") != "ready" or state["finished"]:
            return snapshot(item, state)
        index = len(state["answers"])
        if index >= len(state["questions"]):
            return snapshot(item, state)
        if int(state.get("served_up_to", -1)) >= index:
            return snapshot(item, state)
        state["served_up_to"] = index
        if guest.save_review_state(db, item, state):
            return snapshot(item, state)
        item = db.get(GuestInterview, identifier, populate_existing=True)
        if item is None:
            raise HTTPException(404,"Practice session unavailable.")
    raise HTTPException(409,"The session changed. Refresh to load your saved question.")


@router.get("/api/v1/guest-interviews/{identifier}", response_model=GuestCurrentResponse,
            response_model_exclude_unset=True)
def current(request: Request, identifier: UUID):
    with request.app.state.session_factory() as db:
        result=served_snapshot(db, guest.owned(db, request, identifier.hex))
        if result["plan_status"]=="pending":
            from .plan_worker import wake_plan_worker
            wake_plan_worker(request.app)
        return result


@router.get("/api/v1/guest-interviews/{identifier}/preparation")
def preparation_status(request: Request, identifier: UUID):
    """Owner-only preparation receipt; no question is exposed or marked served."""
    with request.app.state.session_factory() as db:
        for _ in range(5):
            item = guest.owned(db, request, identifier.hex)
            state = guest.state_of(item)
            if state.get("plan_status") == "pending":
                job = state.get("plan_job") or {}
                deadline = guest.parse_review_time(job.get("deadline"))
                if deadline and utcnow() >= deadline:
                    from .plan_worker import finalize
                    finalize(state)
                    if not guest.save_review_state(db, item, state):
                        db.expire_all()
                        continue
                else:
                    from .plan_worker import wake_plan_worker
                    wake_plan_worker(request.app)
            status = state.get("plan_status", "ready")
            receipt = {**preparation_receipt(state), "status": status}
            expected = COUNTS.get(state.get("duration_seconds"))
            questions = state.get("questions", [])
            if (status not in ("pending", "ready") or expected is None
                    or receipt["question_count"] != expected
                    or (status == "ready" and (len(questions) != expected
                        or any(not isinstance(q.get("text"), str) or not q["text"].strip()
                               or not isinstance(q.get("checks"), list) for q in questions)))):
                raise HTTPException(409, "Your interview plan is incomplete. Retry setup.")
            return JSONResponse({"url": f"/guest/studio/{identifier.hex}",
                                 "preparation": receipt,
                                 "fallback": status == "ready" and bool(state.get("plan_fallback", False))},
                                headers={"Cache-Control": "no-store"})
    raise HTTPException(409, "The interview preparation changed. Retry setup.")


@router.get("/guest/studio/{identifier}", include_in_schema=False)
def studio_page(request: Request, identifier: UUID):
    with request.app.state.session_factory() as db:
        item = guest.owned(db, request, identifier.hex)
        state = guest.state_of(item)
    if state["finished"]:
        return RedirectResponse(f"/guest/score/{item.id}", status_code=303)
    saved_turns = "".join(
        f'<article class="ic-saved-card" data-saved-index="{i}"><strong>Q{i+1} / {"Skipped" if answer.get("skipped") else "Answer saved"}</strong><p>{escape(state["questions"][i]["text"])}</p><p>{escape(answer.get("text") or "No spoken answer captured.")}</p></article>'
        for i, answer in enumerate(state["answers"]) if i < len(state["questions"]))
    duration = state.get("duration_seconds") or 0
    content = fill(template("guest-studio.html"), {
        "META": metadata(f"/guest/studio/{item.id}", "Interview Studio", allowed=False),
        "DURATION_LABEL": f"{duration//60:02d}:{duration%60:02d}",
        "ANSWERED": len(state["answers"]), "SAVED_TURNS": saved_turns,
        "SETUP_LINK": escape("/guest/setup?" + urlencode({**retry_fields(state),"role":item.category_id,"level":state["level"],"focus":state["focus"],"tracks":",".join(state.get("focus_tracks",[])),"article":state["article"],"duration":duration}),quote=True),
        "ROLE": escape(state["role"]), "LEVEL": LEVELS[state["level"]], "ID": item.id,
        "FOCUS": escape((ARTICLES[state["article"]][0]+(" / "+focus_description(state,"") if state.get("focus_tracks") and state["focus_tracks"][0].startswith("article-") else "")) if state.get("article") in ARTICLES else focus_description(state,FOCUSES[state["focus"]])),
        "MODE": ("Prepared practice / AI review after session" if state["live"] and state.get("fast_interview") else ("Custom role coaching / AI follow-ups" if state["live"] else "Custom role coaching") if state.get("custom_role") else "Instant practice / AI review" if state["live"] else "Reference practice"),
        "TIMED": "true" if guest.timed(state) else "false", "DURATION": state.get("duration_seconds") or 0,
        "TOTAL": guest.turn_count(state),
        "PLAN_WAITING":"true" if state.get("plan_status")=="pending" or adaptive_turn.preparing(state) else "false",
        "FAST_INTERVIEW":"true" if state.get("fast_interview") else "false",
    })
    return HTMLResponse(content, headers={"Cache-Control":"no-store"})


class AnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    index: int = Field(ge=0, lt=guest.MAX_TURN_COUNT, strict=True)
    text: str = Field(min_length=1, max_length=4000)
    duration_ms: int | None = Field(default=None, ge=1000, le=120000, strict=True)
    lighting: Literal["dim", "moderate", "bright"] | None = None
    camera_motion: Literal["steady", "movement"] | None = None
    capture: Literal["voice"] | None = None
    pending_transcript_id: str | None = Field(default=None,min_length=1,max_length=64)
    source: Literal["browser_stt","hosted_stt"] | None = None


REVIEW_ATTEMPTS = 3
logger = logging.getLogger(__name__)


REVIEW_BATCH = 32
REVIEW_SCAN_ATTEMPTS = 4
EXPIRED_GUEST_BATCH = 128


def review_lease(agents, job_deadline=None):
    now = utcnow()
    lease = now + timedelta(seconds=agents.timeout * 3 + 10)
    return min(lease, job_deadline).isoformat() if job_deadline else lease.isoformat()


def wake_review_worker(app):
    loop = getattr(app.state, "review_loop", None)
    event = getattr(app.state, "review_wake", None)
    if loop and event and not loop.is_closed():
        loop.call_soon_threadsafe(event.set)


def queue_fast_reviews(request, state, identifier):
    """Queue only completed, authorized spoken turns. No inference in request."""
    if not state.get("fast_interview") or not state.get("finished") or not state.get("live"):
        return False
    agents = request.app.state.guest_agents
    permitted = bool(agents and (not getattr(agents, "cloud_plan_enabled", False)
                                or state.get("cloud_text_consent")))
    gate = gate_for(request)
    if permitted and gate and gate.requires_agent(agents):
        permitted = agent_allowed(request, agents)
        if permitted:
            state["beta_cloud_grant"] = gate.grant(request, identifier)
            permitted = bool(state["beta_cloud_grant"])
    now = utcnow()
    queued = False
    for index, row in enumerate(state["answers"]):
        if (row.get("skipped") or not row.get("text") or guest.has_review_job(row)
                or row.get("review_status") or state["questions"][index].get("kind") == "closing"):
            continue
        if permitted:
            row.update(review_until=now.isoformat(),
                       review_job_until=(now+timedelta(minutes=10)).isoformat(),
                       review_attempts=0, review_status="queued")
            queued = True
        else:
            guest.finish_review(row, "fallback")
    return queued


def fast_turn_response(db, item, state, request):
    """Atomically save answer/skip, next displayed slot, and completed review queue."""
    queued = queue_fast_reviews(request, state, item.id)
    if not state["finished"]:
        state["served_up_to"] = max(int(state.get("served_up_to", -1)), len(state["answers"]))
    response = snapshot(item, state)
    guest.save_state(db, item, state, guest.review_deadline(state))
    if queued:
        wake_review_worker(request.app)
    return response


async def enrich_saved_turn(factory, agents, identifier, marker, state, count, gate=None):
    """A provider may fail after mutating its private state; never merge that mutation."""
    want_followup=not state.get("fast_interview") and guest.timed(state) and not state["finished"] and (bool(state.get("custom_role")) and count+2<len(state["questions"]) and state["questions"][count+2].get("kind")!="closing" or (not state.get("custom_role") and state.get("duration_seconds")!=900 and not state.get("adaptive_quick") and count==0 and len(state["answers"])<2))
    state["finished"]=not want_followup
    suggestion=None
    row=state["answers"][count]
    lease, deadline = guest.parse_review_time(marker), guest.review_job_deadline(row)
    now = utcnow()
    if not session_allowed(gate,agents,state,identifier) or not lease or not deadline or min(lease, deadline) <= now:
        guest.fail_review(factory, identifier, count, marker, REVIEW_ATTEMPTS)
        return
    # Bound both transport and total attempt duration, even if a provider
    # implementation forgets to apply its own network timeout.
    timeout = min(agents.timeout * 3, (min(lease, deadline)-now).total_seconds())
    try:
        with owner_scope(state.get("ai_owner")):
            reviewed=bool(await asyncio.wait_for(agents.improve_turn(state,count), timeout=timeout))
        reviewed = reviewed or bool(row.get("clarity")) or (
            row.get("review_source") == "llm" and row.get("coverage") is not None)
        if want_followup and state["questions"][count+1]["source"]=="adaptive":
            suggestion=state["questions"][count+1]
    except Exception:
        logger.warning("Guest review attempt failed")
        reviewed=False
    if reviewed:
        guest.merge_review(factory,identifier,count,marker,row,suggestion)
    else:
        guest.fail_review(factory,identifier,count,marker,REVIEW_ATTEMPTS)


async def recover_pending_reviews(factory, agents, *, repair_orphans=True, gate=None):
    """Clean terminal jobs and retry only expired leases; page candidates by ID."""
    cursor = None
    retries = 0
    while True:
        with factory() as db:
            indexed = GuestInterview.pending_until.is_not(None)
            if repair_orphans:
                # Previous versions could erase pending_until before removing
                # row metadata. Repair those once on startup without a schema change.
                indexed = or_(indexed, GuestInterview.state.contains('"review_until":'),
                              GuestInterview.state.contains('"review_job_until":'),
                              GuestInterview.state.contains('"review_attempts":'))
            query=select(GuestInterview.id).where(
                indexed, or_(GuestInterview.claimed_session_id.is_not(None),GuestInterview.expires_at > utcnow()))
            if cursor is not None:
                query=query.where(GuestInterview.id > cursor)
            identifiers=list(db.scalars(query.order_by(GuestInterview.id).limit(REVIEW_BATCH)))
        if not identifiers:
            return
        cursor=identifiers[-1]
        for identifier in identifiers:
            for index in range(guest.MAX_TURN_COUNT + 1):
                marker=None
                with factory() as db:
                    item=db.get(GuestInterview,identifier)
                    now=utcnow()
                    if not item or (item.claimed_session_id is None and item.expires_at<=now):
                        break
                    state=guest.state_of(item)
                    if index>=len(state["answers"]) or index>=guest.MAX_TURN_COUNT:
                        # Remove or repair stale summary indexes even if no row
                        # needed re-leasing on this sweep.
                        if item.pending_until != guest.review_deadline(state):
                            guest.save_review_state(db,item,state)
                        break
                    row=state["answers"][index]
                    if not guest.has_review_job(row):
                        continue
                    deadline=guest.review_job_deadline(row)
                    lease=guest.parse_review_time(row.get("review_until"))
                    attempts=guest.review_attempts(row)
                    if (state.get("fast_interview") and (not state.get("finished") or (getattr(agents,"cloud_plan_enabled",False) and not state.get("cloud_text_consent")))
                            or not session_allowed(gate,agents,state,identifier) or not deadline or not lease or deadline<=now or attempts is None
                            or (lease<=now and (attempts>=REVIEW_ATTEMPTS or agents is None or not row.get("review_job_until")))):
                        guest.finish_review(row,"fallback")
                    elif lease>now or retries>=REVIEW_SCAN_ATTEMPTS:
                        continue
                    else:
                        marker=review_lease(agents,deadline)
                        row.update(review_until=marker,review_attempts=attempts+1,review_status="running")
                    if not guest.save_review_state(db,item,state):
                        continue
                # Commit/close the lease transaction before network inference.
                if marker:
                    retries+=1
                    await enrich_saved_turn(factory,agents,identifier,marker,state,index,gate)
        if len(identifiers)<REVIEW_BATCH:
            return


async def review_recovery_loop(app):
    app.state.review_loop=asyncio.get_running_loop()
    app.state.review_wake=asyncio.Event()
    repair_orphans=True
    while True:
        try:
            with app.state.session_factory.begin() as db:
                guest.purge_expired(db,utcnow(),limit=EXPIRED_GUEST_BATCH)
            await recover_pending_reviews(app.state.session_factory,app.state.guest_agents,repair_orphans=repair_orphans,gate=getattr(app.state,"beta_gate",None))
            repair_orphans=False
        except Exception:
            logger.warning("Guest review recovery scan failed")
        try:
            await asyncio.wait_for(app.state.review_wake.wait(),5)
        except TimeoutError:
            pass
        app.state.review_wake.clear()


@router.post("/api/v1/guest-interviews/{identifier}/begin")
def begin_timed(request: Request, identifier: UUID):
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex)
        state=guest.state_of(item)
        if state.get("plan_status", "ready") != "ready":
            raise HTTPException(409,"Your interview is preparing. Wait until the plan is ready.")
        if not state["finished"] and guest.timed(state) and not state.get("started_at"):
            guest.open_clock(state)
            guest.save_state(db,item,state,guest.review_deadline(state))
        return served_snapshot(db, db.get(GuestInterview,identifier.hex,populate_existing=True))

class SkipInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    index:int=Field(ge=0,lt=guest.MAX_TURN_COUNT,strict=True)

@router.post("/api/v1/guest-interviews/{identifier}/turn-start")
def begin_answer(request: Request, identifier: UUID, data: SkipInput):
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex)
        state=guest.state_of(item)
        if adaptive_turn.preparing(state):
            raise HTTPException(409,"Preparing your next question.")
        if (not guest.timed(state) or not state.get("started_at") or state["finished"]
                or data.index!=len(state["answers"])):
            raise HTTPException(409,"This question is not available.")
        if guest.speech_clock(state) and not state.get("turn_deadline"):
            if guest.clock_remaining(state,"answer_wait_deadline")==0:
                raise HTTPException(409,"Answer waiting time has expired.")
            guest.start_answer_clock(state)
            guest.save_state(db,item,state,guest.review_deadline(state))
        return served_snapshot(db, db.get(GuestInterview,identifier.hex,populate_existing=True))


@router.post("/api/v1/guest-interviews/{identifier}/skip")
def skip_timed(request: Request, identifier: UUID, data: SkipInput):
    with request.app.state.session_factory() as db:
        item=guest.owned(db,request,identifier.hex)
        state=guest.state_of(item)
        count=len(state["answers"])
        if adaptive_turn.preparing(state):
            raise HTTPException(409,"Preparing your next question.")
        if data.index<count and state["answers"][data.index].get("skipped"):
            return served_snapshot(db, item)
        deadline="turn_deadline" if state.get("turn_deadline") else "answer_wait_deadline"
        if (not guest.timed(state) or not state.get(deadline) or state["finished"] or
                data.index!=count or guest.clock_remaining(state,deadline)>0):
            raise HTTPException(409,"The answer timer has not expired.")
        state["answers"].append(guest.skipped_answer(state["questions"][count] if state.get("extended_scoring") else None))
        state["finished"]=len(state["answers"])>=guest.turn_count(state) or guest.clock_remaining(state,"call_deadline")==0
        if not state["finished"]:
            if state.get("duration_seconds")==900 or state.get("adaptive_quick"):guest.contextualize_next(state,len(state["answers"]))
            guest.set_turn_clock(state)
        else:
            if not guest.spoken_count(state):
                return guest.discard_empty(db,item)
            state["finished_at"]=utcnow().isoformat()
        if state.get("fast_interview"):
            return fast_turn_response(db,item,state,request)
        guest.save_state(db,item,state,guest.review_deadline(state))
        return served_snapshot(db, db.get(GuestInterview,identifier.hex,populate_existing=True))

@router.post("/api/v1/guest-interviews/{identifier}/answer")
async def answer(request: Request, identifier: UUID, data: AnswerInput, background_tasks: BackgroundTasks):
    factory = request.app.state.session_factory
    agents = request.app.state.guest_agents
    with factory() as db:
        item = guest.owned(db, request, identifier.hex)
        state = guest.state_of(item)
        count = len(state["answers"])
        if state.get("plan_status","ready")!="ready":
            raise HTTPException(409,"Your interview is preparing.")
        if getattr(agents,"cloud_plan_enabled",False) and not state.get("ai_owner"):
            user=guest.user_for(db,request)
            state["ai_owner"]="user:"+str(user.id) if user else "guest:"+item.owner_digest
        if adaptive_turn.preparing(state):
            raise HTTPException(409,"Preparing your next question. Your saved answer is safe.")
        adaptive_turn.expire_if_needed(state)
        if data.index < count and (state["answers"][data.index]["text"] == data.text
                and not data.pending_transcript_id
                or data.pending_transcript_id and
                state["answers"][data.index].get("pending_transcript_id")==data.pending_transcript_id):
            return served_snapshot(db, item)
        if data.index != count or state["finished"] or count>=guest.turn_count(state):
            raise HTTPException(409, "This turn is not available. Load the current question.")
        if state.get("voice",{}).get("mode")=="hosted" and not data.pending_transcript_id and data.source!="browser_stt":
            raise HTTPException(422,"Use the microphone or the explicit browser speech fallback.")
        if data.source=="hosted_stt" and not data.pending_transcript_id:
            raise HTTPException(422,"Hosted transcript is missing. Retry transcription.")
        if guest.timed(state):
            if not state.get("started_at"):raise HTTPException(409,"Start the voice call first.")
            if data.capture!="voice":raise HTTPException(422,"Only captured spoken answers are accepted in this timed interview.")
            if guest.speech_clock(state) and not state.get("turn_deadline"):
                # A captured final answer can arrive before the onset request on a slow link.
                if guest.clock_remaining(state,"answer_wait_deadline")==0:
                    raise HTTPException(409,"Answer waiting time has expired.")
                guest.start_answer_clock(state)
            if data.pending_transcript_id:
                from .transcription_timing import pending_answer
                transcript=pending_answer(state,data.pending_transcript_id,count,utcnow(),guest.parse_review_time)
                # The server-created transcript, never client text, is authoritative.
                duration=transcript.get("duration_ms")
                data=data.model_copy(update={"text":transcript["text"],
                    "duration_ms":duration if type(duration) is int and 1000<=duration<=120000 else None})
            elif utcnow()>datetime.fromisoformat(state["turn_deadline"])+timedelta(seconds=5):
                raise HTTPException(409,"Answer time has expired.")
        elif data.pending_transcript_id:
            raise HTTPException(409,"Hosted transcription is unavailable for this interview.")
        state["answers"].append(guest.make_answer(state["questions"][count], data))
        if data.pending_transcript_id:
            state["answers"][-1]["pending_transcript_id"]=data.pending_transcript_id
            state["answers"][-1]["speech_source"]="hosted_stt"
        elif data.source=="browser_stt":
            state["answers"][-1]["speech_source"]="browser_stt"
        if state.get("voice") or data.pending_transcript_id:
            state.pop("pending_transcript",None)
            for key in ("recording_stop","transcript_job"):
                state.get("voice",{}).pop(key,None)
        state["finished"] = len(state["answers"]) >= guest.turn_count(state) or (guest.timed(state) and guest.clock_remaining(state,"call_deadline")==0)
        if guest.timed(state) and not state["finished"]:
            guest.contextualize_next(state,count+1)
            guest.set_turn_clock(state)
        if guest.timed(state) and state["finished"]:state["finished_at"]=utcnow().isoformat()
        if state.get("fast_interview"):
            return fast_turn_response(db,item,state,request)
        dispatch = agents is not None and state["live"] and (not getattr(agents,"cloud_plan_enabled",False) or state.get("cloud_text_consent")) and (state.get("duration_seconds")!=900 or state["questions"][count].get("kind")!="closing")
        gate=gate_for(request)
        if dispatch and gate and gate.requires_agent(agents):
            dispatch=agent_allowed(request,agents)
            if dispatch:state["beta_cloud_grant"]=gate.grant(request,identifier.hex)
        job_deadline=utcnow()+timedelta(minutes=10) if dispatch else None
        marker = review_lease(agents,job_deadline) if dispatch else None
        if marker:
            state["answers"][count].update(review_until=marker, review_job_until=job_deadline.isoformat(),
                                           review_attempts=1,review_status="running")
        budget=adaptive_turn.deadline_seconds()
        inline=bool(dispatch and budget>0 and adaptive_turn.eligible(state,count+1))
        if inline:
            state["next_question_pending"]={"index":count+1,"marker":marker,
                "until":(utcnow()+timedelta(seconds=budget)).isoformat()}
        guest.save_state(db, item, state, guest.review_deadline(state))
    if inline:
        await adaptive_turn.prepare_next(factory,agents,identifier.hex,marker,state,count,gate=gate)
    elif dispatch:
        background_tasks.add_task(enrich_saved_turn, factory, agents, identifier.hex, marker, state, count, gate)
    with factory() as db:
        return served_snapshot(db, guest.owned(db, request, identifier.hex))


@router.post("/api/v1/guest-interviews/{identifier}/finish")
def finish(request: Request, identifier: UUID):
    with request.app.state.session_factory() as db:
        item = guest.owned(db, request, identifier.hex)
        state = guest.state_of(item)
        if not state["finished"]:
            if not guest.spoken_count(state):
                return guest.discard_empty(db,item)
            state["finished"] = True
            if guest.timed(state):state["finished_at"]=utcnow().isoformat()
            queued=queue_fast_reviews(request,state,item.id)
            guest.save_state(db, item, state, guest.review_deadline(state))
            if queued:wake_review_worker(request.app)
        return {"url": f"/guest/score/{item.id}"}


def score_markup(state, busy=False):
    score = guest.score_for(state)
    if busy:
        return '<p role="status">Reviewing your saved answers…</p>'
    value = score["value"]
    if value is None:
        return '<p>No scored answers available for this session.</p>'
    return (f'<p class="g-tag">{escape(score["label"])}</p><p class="g-score">{value}<span> / 100</span></p>'
            f'<p>{score["reviewed"]} of {len(state["answers"])} submitted answers reviewed.</p>')


def call_meta(state):
    if not guest.timed(state):return ""
    limit=state["duration_seconds"]
    skipped=sum(bool(row.get("skipped")) for row in state["answers"])
    elapsed=""
    if state.get("started_at") and state.get("finished_at"):
        total=max(0,round((datetime.fromisoformat(state["finished_at"])-datetime.fromisoformat(state["started_at"])).total_seconds()))
        elapsed=f" / {total}s elapsed"
    return (f'<span class="px-2.5 py-1 rounded-md bg-light-surface-alt border border-light-outline-variant">'
            f'Voice-only / {limit//60} min {"answer time" if guest.speech_clock(state) else "max"}{elapsed} / {skipped} skipped</span>')

def filler_tokens(row):
    if row.get("capture")!="voice":return []
    return re.findall(r"\b(?:um+|uh+|erm+|hmm+)\b",row.get("text",""),re.I)


def report_review_presentation(state):
    progress = guest.report_review_progress(state)
    pending = progress["pending"]
    completed = progress["complete"]
    fallback = progress["fallback"]
    reference = progress["reference_only"]
    summary = (f'{progress["resolved"]} of {progress["total"]} answers resolved. '
               f'{completed} extra review{"s" if completed != 1 else ""} completed; '
               f'{fallback} extra review{"s" if fallback != 1 else ""} unavailable; '
               f'{reference} without extra review; {pending} pending. '
               + ("Saved evidence remains available while optional coaching is processing." if pending
                  else "Saved evidence remains available. Extra coaching is not a new competency score."))
    return {"REVIEW_PENDING_COUNT": pending, "REVIEW_SUMMARY": escape(summary),
            "REVIEW_TOTAL": max(1, progress["total"]), "REVIEW_RESOLVED": progress["resolved"]}


def quick_score_presentation(state, busy):
    """Presentation only: use existing saved coverage; never invent sub-scores."""
    answers = state["answers"]
    score = guest.score_for(state)
    value = score["value"]
    reviewed = score["reviewed"]
    covered, missed = [], []
    highlight = None
    clarity_count, timed_count, duration_ms = 0, 0, 0
    for index, answer in enumerate(answers):
        if answer.get("skipped"):continue
        clarity_count += bool(answer.get("clarity"))
        if answer.get("duration"):
            timed_count += 1
            duration_ms += answer["duration"]
        coverage = answer.get("coverage") or {}
        for check in coverage.get("checks", []):
            pair = (index + 1, check["label"])
            if check["detected"]:
                covered.append(pair)
            else:
                missed.append(pair)
                if highlight is None:
                    highlight = pair
    total = guest.spoken_count(state)
    voice_rows=[row for row in answers if row.get("capture")=="voice"]
    fillers=sum(len(filler_tokens(row)) for row in voice_rows)
    skipped_count = len(answers)-total
    summary = ("Your answers are saved. This is preliminary coverage; final feedback is being reviewed."
               if busy else f"{reviewed} of {total} submitted answers reviewed. "
               + ("Coverage reflects the available rubric, not a hiring decision." if value is not None else "No scored answers available for this session."))
    if state.get("duration_seconds")==900 or state.get("adaptive_quick"):
        coached=sum(bool(row.get("coaching")) for row in answers)
        if state.get("extended_scoring"):
            captured_assessed=sum(row.get("coverage") is not None and not row.get("skipped") for row in answers)
            slots=guest.assessment_slots(state)
            closing_note="" if state.get("adaptive_quick") else "Closing reflections are unscored. "
            summary=(f"{reviewed} of {slots} assessment slots resolved; {captured_assessed} spoken assessed answers. "
                     f"{coached} answers have transcript coaching. Timed-out assessed questions receive zero reference points. "
                     +closing_note+"This is reference coverage, not semantic accuracy or a hiring decision.")
            if reviewed<slots:summary+=" This is a partial attempt."
            if busy:summary+=" Optional AI coaching is syncing."
        else:
            summary+= f" Full interview: {coached} answers have transcript coaching. The numerical score covers assessed reference questions only; closing reflections are unscored."
    if not state.get("extended_scoring") and value is not None and score["label"]=="Partial reference coverage":
        summary+=f" Partial reference coverage: {reviewed} of {guest.assessment_slots(state)} planned assessment slots resolved."
    if skipped_count:summary+=f" {skipped_count} timed question(s) had no captured answer."
    if state.get("score_correction"):
        summary+=" Re-evaluated using updated reference criteria; the original transcript and questions are unchanged."
    if state.get("custom_role"):
        summary=f"{total} spoken answers saved. This custom role has no calibrated competency score. Review qualitative coaching and your own examples."
    def items(pairs, fallback):
        rows = [f'<li class="ic-score-list-item flex items-start gap-2.5 font-body text-body-sm text-light-on-surface"><span>Q{number}: {escape(label)}</span></li>'
                for number, label in pairs[:3]]
        return "".join(rows) or f'<li class="font-body text-body-sm text-light-on-surface-variant">{fallback}</li>'
    if highlight:
        number, to_improve = highlight
        title = f"Question {number}: " + state["questions"][number - 1]["text"]
        rewrite = "Address this criterion in your own words: " + to_improve
        rewrite_note = "Explain your approach, why it matters, and how you would verify the result."
    elif total:
        title = "Review your submitted answers"
        rewrite = "Choose one specific example and explain the reasoning, your own contribution, and the result."
        rewrite_note = "Use measurements only when you have actually measured them."
    else:
        title = "Your next practice session"
        rewrite = "Submit an answer in your next session to get evidence-based feedback."
        rewrite_note = "No answer was submitted yet."
    return {
        "SCORE_VALUE": str(value) if value is not None else "&mdash;",
        "SCORE_OFFSET": f"{263.89 * (1 - (value or 0) / 100):.2f}",
        "SCORE_LABEL": escape(score["label"] if state.get("custom_role") else score["label"] if state.get("extended_scoring") and value is not None else "Preliminary coverage" if busy and value is not None else "Review pending" if busy else score["label"] if value is not None else "Not scored"),
        "SCORE_SUMMARY": escape(summary),
        "LEVEL": escape(LEVELS[state["level"]]), "FOCUS": escape((ARTICLES[state["article"]][0]+" / "+focus_description(state,state.get("article_focus",""))) if state.get("article") in ARTICLES else focus_description(state,FOCUSES[state["focus"]])),
        "COVERAGE": str(value or 0),
        "SIGNAL_ONE_VALUE": f"{value}%" if value is not None else "Not scored",
        "SIGNAL_ONE_NOTE": escape("Custom role coaching has no calibrated assessment slots." if state.get("custom_role") else f"{reviewed} of {guest.assessment_slots(state)} assessment slots resolved." if state.get("extended_scoring") else f"{reviewed} of {total} submitted answers reviewed."),
        "SIGNAL_TWO_VALUE": f"{clarity_count}/{total}" if total else "&mdash;",
        "SIGNAL_TWO_NOTE": "Answers with clarity feedback, not a separate numerical score.",
        "SIGNAL_THREE_VALUE": f"{round(duration_ms/1000)}s" if timed_count else "Not measured",
        "SIGNAL_THREE_NOTE": escape(f"Dictation time including pauses, {timed_count} answers." if timed_count else "No speech timing captured for this session."),
        "SIGNAL_FOUR_VALUE": str(fillers) if voice_rows else "Not measured",
        "SIGNAL_FOUR_NOTE": "Filler tokens present in captured transcript; recognition may omit them. Not a delivery score." if voice_rows else "Filler-word scoring is not available for this session.",
        "CALL_META":call_meta(state),
        "KEEP_ITEMS": items(covered, "No demonstrated rubric criteria recorded yet."),
        "FIX_ITEMS": items(missed, "No missing rubric criteria recorded; review the full report for context."),
        "HIGHLIGHT_TITLE": escape(title),
        "REWRITE_TEXT": escape(rewrite),
        "REWRITE_NOTE": escape(rewrite_note),
        "ORIGINAL_TEXT": "Your submitted answers are available in the free full report after signup or sign-in.",
        "ORIGINAL_NOTE": "Your actual transcript is kept private and is not shown in the guest preview.",
    }


def stitch_score_presentation(state, user, item_id, *, saved=False):
    """Real saved metrics and question coverage; guest preview exposes no answer text."""
    from .guest_report_plan import completion_points, planned_evidence, score_plan_cards
    score=guest.score_for(state)
    answers=state["answers"]
    value=score["value"]
    reviewed=score["reviewed"]
    spoken=guest.spoken_count(state)
    duration=state.get("duration_seconds") or 0
    slots=guest.assessment_slots(state)
    total=guest.turn_count(state)
    data=[];covered=[];missed=[]
    voice_rows=[row for row in answers if row.get("capture")=="voice" and not row.get("skipped")]
    captured_ms=sum(row.get("duration") or 0 for row in voice_rows)
    fillers=sum(len(filler_tokens(row)) for row in voice_rows)
    for index, row in enumerate(answers):
        coverage=row.get("coverage") or {}
        criteria=coverage.get("total",0)
        matched=coverage.get("matched",0)
        qscore=round(100*matched/criteria) if criteria else None
        duration_ms=row.get("duration") if row.get("capture")=="voice" and not row.get("skipped") else None
        words=len(re.findall(r"\b[\w\x27-]+\b",row.get("text",""))) if duration_ms else 0
        pace=round(words*60000/duration_ms) if duration_ms and duration_ms>=1000 and words else None
        status="Skipped" if row.get("skipped") else "Reference assessed" if qscore is not None else "Not scored"
        data.append({"q":index+1,"score":qscore,"matched":matched,"criteria":criteria,"pace":pace,
                     "seconds":round(duration_ms/1000) if duration_ms else None,"status":status})
        if row.get("skipped"):continue
        for check in coverage.get("checks",[]):
            (covered if check["detected"] else missed).append((index+1,check["label"]))
    data=completion_points(state,data,public_preview=True)
    metrics=[
       (score["label"] if value is not None else "Reference coverage",f"{value}%" if value is not None else "Not scored",value,"Matched saved reference criteria; partial attempts are not complete scores." if score["label"]=="Partial reference coverage" else "Matched reference criteria"),
       ("Reviewed",f"{reviewed}/{slots}" if slots else f"{reviewed}/{total}",min(100,round(100*reviewed/slots)) if slots else None,"Assessment slots resolved" if slots else "Planned questions, none reviewed"),
       ("Capture time",f"{round(captured_ms/1000)}s" if captured_ms else "Not measured",min(100,round(captured_ms/10/duration)) if captured_ms and duration else None,"Includes recognition pauses"),
       ("Fillers",str(fillers) if voice_rows else "Not measured",None,"Captured tokens, not a score"),
    ]
    cards="".join(f'<div><div class="ic-score-metric-head"><span>{escape(label)}</span><span class="ic-score-metric-value">{escape(display)}</span></div>'
        +(f'<progress class="ic-score-meter" aria-label="{escape(label)}" max="100" value="{percent}"></progress>' if percent is not None else '<div class="ic-score-meter" aria-hidden="true"></div>')
        +f'<span class="ic-score-metric-note">{escape(note)}</span></div>' for label,display,percent,note in metrics)
    table="".join(f'<div class="ic-score-data-row"><span>{escape(label)}</span><strong>{escape(display)}</strong></div>' for label,display,_,_ in metrics)
    def evidence(pairs,fix):
        cls="ic-score-evidence-card ic-fix" if fix else "ic-score-evidence-card"
        icon="arrow_upward" if fix else "check_circle"
        items="".join(f'<li class="{cls}"><span class="material-symbols-outlined" aria-hidden="true">{icon}</span><div><strong>Q{q}</strong><p>{escape(label)}</p></div></li>' for q,label in pairs[:3])
        if items:return items
        intro="No assessed improvement points yet." if fix else "No assessed strengths yet."
        if spoken and reviewed:
            intro="No missing reference criteria recorded." if fix else "No demonstrated reference criteria recorded."
        plan="".join(f'<li class="{cls} ic-plan-neutral"><span class="material-symbols-outlined" aria-hidden="true">fact_check</span><div><strong>Q{q} &middot; {escape(label)}</strong><p>{escape(msg)}</p></div></li>' for q,label,msg in planned_evidence(state,fix))
        return f'<li class="{cls} ic-plan-neutral"><div><strong>{intro}</strong><p>These are planned assessment guides, not personal results.</p></div></li>'+plan
    intent=urlencode({"view":"guest-report","id":item_id})
    register=f"/register?{escape(intent)}";login=f"/login?{escape(intent)}"
    primary="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-full bg-cobalt text-surface-white font-body text-label-md hover:bg-cobalt-dark transition-colors"
    secondary="w-full inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full bg-ink border border-dark-border text-surface-white font-body text-label-md hover:bg-surface-white hover:text-ink transition-colors"
    action=(f'<button type="button" id="guest-claim" class="{primary}">Open my free report</button>' if user else
            f'<a id="cta-create-account-btn" class="{primary}" href="{register}"><span class="material-symbols-outlined text-lg" aria-hidden="true">person_add</span>Create Free Account &amp; Unlock</a>'
            f'<a id="cta-signin-btn" class="{secondary}" href="{login}"><span class="material-symbols-outlined text-lg" aria-hidden="true">login</span>Sign In to Existing Account</a>')
    if saved:
        action=f'<a id="saved-report-link" class="{primary}" href="/guest/report/{escape(item_id,quote=True)}">View Full Report</a><a class="{secondary}" href="/guest/history">Back to Interview History</a>'
    return {"CHART_DATA":escape(json.dumps({"overall":value,"points":data},separators=(",",":")),quote=True),
            "EXACT_SCORE_OFFSET":f"{314.16*(1-(value or 0)/100):.2f}","SCORE_DISPLAY":f"{value} / 100" if value is not None else "Not scored",
            "TOTAL":total,"DURATION_TEXT":f"{duration//60} min mode" if duration else "Untimed practice",
            "METRIC_CARDS":cards,"METRIC_TABLE":table,"KEEP_CARDS":evidence(covered,False),"FIX_CARDS":evidence(missed,True),"QUESTION_PLAN_CARDS":score_plan_cards(data),
            "KEEP_COUNT":min(3,len(covered)),"FIX_COUNT":min(3,len(missed)),
            "AUTH_STATE":"authenticated" if user else "guest","ACCOUNT_LABEL":"Signed in" if user else "Guest",
            "HEADER_AUTH_ATTRIBUTES":'aria-label="Open saved full report"' if saved else 'aria-haspopup="dialog" aria-controls="auth-modal" aria-expanded="false"',"HEADER_ACTION":"Open Full Report" if user else "Save &amp; Unlock","GATE_BADGE":"Saved to Your History" if saved else "Save Your Progress" if user else "Guest Session &middot; Save Your Progress",
            "FOOTER_ACCOUNT":"Saved interview &middot; In your history" if saved else "Signed in &middot; Save to interview history" if user else "Guest session active &middot; Sign in to save permanently",
            "GATE_TITLE":"Open your full detailed report &amp; track progress" if user else "Unlock your full detailed report &amp; track progress",
            "GATE_COPY":"This interview is already saved. Open your detailed report to inspect question-by-question evidence and track matching practice results." if saved else "Save this interview to your account, inspect question-by-question reference criteria and track comparable practice results." if user else "Create a free account or sign in to keep this interview in your history, inspect question-by-question scoring with saved transcript evidence, and track comparable practice results.",
            "REPORT_ACTION":action}


@router.get("/guest/score/{identifier}", include_in_schema=False)
def quick_score(request: Request, identifier: UUID):
    with request.app.state.session_factory() as db:
        item = guest.owned(db, request, identifier.hex)
        user = guest.user_for(db, request)
        state = guest.state_of(item)
    if not state["finished"]:
        return RedirectResponse(f"/guest/studio/{item.id}", status_code=303)
    saved = item.claimed_session_id is not None
    # guest.owned has already verified ownership; explicit archive preview
    # keeps the original default redirect after claiming a report.
    if saved and request.query_params.get("preview") != "1":
        return RedirectResponse(f"/guest/report/{item.id}", status_code=303)
    intent = urlencode({"view": "guest-report", "id": item.id})
    content = fill(template("guest-score-exact.html"), {
        "ID": item.id, "ROLE": escape(state["role"]), "COUNT": guest.spoken_count(state),
        **quick_score_presentation(state, guest.pending(item)), **report_review_presentation(state),
        **stitch_score_presentation(state,user,item.id,saved=saved),
        "META":metadata(f"/guest/score/{item.id}", "Quick Score", allowed=False),
        "SETUP_LINK":escape("/guest/setup?"+urlencode({**retry_fields(state),"role":item.category_id,"level":state["level"],"focus":state["focus"],"tracks":",".join(state.get("focus_tracks",[])),"article":state["article"],"duration":state.get("duration_seconds") or 60}),quote=True),
        "PENDING": "true" if guest.pending(item) else "false",
        "REGISTER_URL": f"/guest/report/{item.id}" if saved else "#guest-claim" if user else f"/register?{escape(intent)}",
        "LOGIN_URL": f"/login?{escape(intent)}",
        "OPEN": "true" if user and not saved and request.query_params.get("open") == "1" else "false",
        "ACTION": ('<button class="g-primary" id="guest-claim">Open my free report</button>' if user else
                   f'<a class="g-primary" href="/register?{escape(intent)}">Create free account to view report</a>'
                   f'<a class="g-secondary" href="/login?{escape(intent)}">Sign in</a>'),
    })
    return HTMLResponse(content, headers={"Cache-Control":"no-store"})


@router.post("/api/v1/guest-interviews/{identifier}/claim")
def claim_report(request: Request, identifier: UUID):
    with request.app.state.session_factory() as db:
        user = guest.user_for(db, request)
        if user is None:
            raise HTTPException(401, "Sign in to attach the report to your account.")
        item = guest.owned(db, request, identifier.hex)
        state = guest.state_of(item)
        if not state["finished"]:
            raise HTTPException(409, "Finish the interview before saving the report.")
        guest.claim(db, item, state, user)
    return {"url": f"/guest/report/{identifier.hex}"}


def answer_cards(state):
    """Render original transcript, available evidence and real stored feedback."""
    cards = []
    for index, row in enumerate(state["answers"]):
        question = state["questions"][index]
        q = question["text"]
        source = row.get("review_source")
        coverage = row.get("coverage") or {}
        findings = coverage.get("checks", [])
        total = coverage.get("total", 0)
        matched = coverage.get("matched", 0)
        score = f"{round(matched * 100 / total)} / 100" if total else "Not scored"
        source_label = "Time limit reached" if row.get("skipped") else "AI model review" if source == "llm" else "Reference checks" if source == "reference" else {"follow-up":"Follow-up discussion","closing":"Closing reflection","practice":"Role exploration"}.get(question.get("source"),"Review unavailable")
        if source=="reference" and question.get("extended_rule") and not row.get("skipped"):
            source_label+=" / "+("Follow-up" if question.get("kind")=="follow-up" else "Main question")
        checks = "".join(
            f'<li><strong class="{"yes" if c["detected"] else "no"}">{escape(c["label"])}: {"Demonstrated" if c["detected"] else "Not demonstrated"}</strong>'
            + (f'<br><q>{escape(c["evidence"])}</q>' if c["evidence"] else "") + "</li>" for c in findings
        )
        clarity = row.get("clarity")
        elapsed = row.get("duration")
        light = row.get("lighting")
        lighting = {"dim": "Add a soft light in front of you.", "moderate": "Scene lighting was moderate.",
                    "bright": "Reduce glare or direct lighting."}
        timing = f"Dictation: about {round(elapsed / 1000)} seconds including pauses" if elapsed else "Timed out without captured speech" if row.get("skipped") else "Speech timing unavailable"
        clarity_note = (escape(clarity["feedback"]) if clarity else "AI review is syncing." if row.get("review_until") and guest.pending_count({"answers":[row]}) else "Clarity feedback is not available for this answer.")
        clarity_evidence = f'<q>{escape(clarity["evidence"])}</q>' if clarity and clarity.get("evidence") else ""
        focus = next((c["label"] for c in findings if not c["detected"]), "")
        advice = ("Practise this question again aloud." if row.get("skipped") else row.get("improvement")) or (f"Add a specific explanation of {focus.lower()}." if focus else
                                            "Check whether your example explains why you chose that approach and how you verified it.")
        coaching=row.get("coaching")
        coaching_panel=""
        if coaching:
            observations="".join(f'<li>{escape(o["label"])}: <q>{escape(o["excerpt"])}</q></li>' for o in coaching["observations"])
            coaching_panel=('<p class="font-label text-label-md text-royal-blue">Practice outline</p>'
                f'<p>{escape(coaching["outline"])}</p>'
                '<p class="font-label text-label-md text-royal-blue">Transcript observations</p>'
                + (f'<ul class="ic-full-rubric">{observations}</ul>' if observations else '<p>No clear action, reasoning or verification phrase captured.</p>')
                + '<p class="g-note">These are wording observations, not technical correctness or hiring scores.</p>'
                f'<p class="font-label text-label-md text-royal-blue">Suggested improvement</p><p>{escape(coaching["next_step"])}</p>')
        model_quotes="".join(f'<li>{escape(item["label"])}: <q>{escape(item["evidence"])}</q></li>' for item in row.get("model_evidence",[]))
        model_panel=('<p class="font-label text-label-md text-royal-blue">AI-identified transcript evidence</p><ul class="ic-full-rubric">'+model_quotes+'</ul>') if model_quotes else ""
        if state.get("custom_role") and state.get("plan_version")=="cloud-custom-v1" and question.get("checks"):
            linked={v["label"]:v["evidence"] for v in row.get("ai_reference_feedback",[])}
            criteria="".join(f'<li><strong>{escape(c["label"])}</strong> '
                +(f'<q>{escape(linked[c["label"]])}</q>' if linked.get(c["label"]) else 'No linked transcript excerpt.')+'</li>'
                for c in question["checks"])
            model_panel+=('<p class="font-label text-label-md text-royal-blue">Reference feedback (AI-generated criteria)</p>'
                '<p class="g-note">Not a calibrated competency score. Linked excerpts are coaching suggestions, not proof of mastery.</p>'
                f'<ul class="ic-full-rubric">{criteria}</ul>')
        voice_note=""
        if row.get("capture")=="voice":
            words=len(re.findall(r"\b[\w'-]+\b",row["text"]))
            tokens=filler_tokens(row)
            voice_note=f"Browser transcript: {words} words, {len(tokens)} captured filler tokens."
            if tokens:voice_note+=" Captured examples: "+", ".join(tokens[:5])+"."
        cards.append(
            '<details class="ic-full-question" data-report-question name="ic-report-questions">'
            f'<summary class="ic-full-question-head"><span class="ic-question-number" aria-label="Question {index+1}">{index+1:02}</span>'
            f'<span class="ic-question-title"><span class="ic-question-kind">{escape(source_label)}</span>'
            f'<span class="ic-question-text">{escape(q)}</span></span>'
            f'<span class="ic-full-question-score {"is-complete" if total and matched==total else "is-partial" if total else "is-unscored"}">{score}</span>'
            '<svg aria-hidden="true" class="ic-question-chevron" width="18" height="18" viewBox="0 0 24 24"><use href="/v2-static/ic-lucide-icons.svg?v=20261225-1#chevron-down"/></svg></summary>'
            '<div class="ic-question-details space-y-3">'
            '<div class="inline-flex rounded-xl bg-light-surface-container p-1 border border-light-outline-variant">'
            '<button type="button" data-report-tab="transcript" aria-pressed="true">Your Transcript</button>'
            '<button type="button" data-report-tab="improve" aria-pressed="false">Improve Answer</button></div>'
            '<div class="p-4 rounded-xl bg-light-surface border border-light-outline-variant space-y-2" data-report-panel="transcript">'
            f'<p class="ic-full-answer-text font-body text-body-sm text-light-on-surface">{escape(row["text"]) if not row.get("skipped") else "No spoken answer captured before the time limit."}</p>'
            f'<p class="font-mono text-mono-sm text-light-on-surface-variant">{escape(timing)}</p><p class="font-body text-body-sm text-light-on-surface-variant">{escape(voice_note)}</p></div>'
            '<div hidden class="p-4 rounded-xl bg-light-surface border border-royal-blue/30 space-y-2" data-report-panel="improve">'
            f'<p class="font-label text-label-md text-royal-blue">Next step</p><p class="font-body text-body-sm">{escape(advice)}</p>'
            f'<p class="font-label text-label-md text-royal-blue">Clarity feedback</p><p class="font-body text-body-sm">{clarity_note}</p>{clarity_evidence}{model_panel}{coaching_panel}'
            '</div>'
            f'<p class="font-label text-label-md text-light-on-surface">Rubric evidence &middot; {escape(source_label)}</p>'
            + (f'<ul class="ic-full-rubric font-body text-body-sm">{checks}</ul>' if checks else '<p class="font-body text-body-sm">Qualitative coaching only; no numerical reference score.</p>')
            + f'<p class="font-body text-body-sm text-light-on-surface-variant">{escape(lighting.get(light, "No lighting observation."))}</p></div></details>'
        )
    return "".join(cards) or '<p>You ended the interview before submitting an answer.</p>'


@router.get("/guest/report/{identifier}", include_in_schema=False)
def report(request: Request, identifier: UUID):
    from .guest_report_view import report_values
    from .guest_report_details import report_details
    with request.app.state.session_factory() as db:
        item = guest.owned(db, request, identifier.hex)
        if item.claimed_session_id is None:
            return RedirectResponse(f"/guest/score/{identifier.hex}", status_code=303)
        user = guest.user_for(db, request)
        state = guest.state_of(item)
        # Same owner boundary as the existing account history.
        if user is None:
            raise HTTPException(status_code=404)
        owned_items = db.scalars(select(GuestInterview).join(
            InterviewSession, GuestInterview.claimed_session_id == InterviewSession.id
        ).where(InterviewSession.user_id == user.id).order_by(GuestInterview.created_at.desc()))
        entries = [(record.id, record.created_at, record.category_id, guest.state_of(record), guest.pending(record)) for record in owned_items]
    retry = urlencode({**retry_fields(state),"role": item.category_id, "level": state["level"], "article": state["article"], "duration": state.get("duration_seconds") or 60, "focus":state["focus"],"tracks":",".join(state.get("focus_tracks",[]))})
    busy=guest.pending(item)
    view=quick_score_presentation(state,busy)
    chart=stitch_score_presentation(state,user,item.id)
    content=fill(template("guest-report-exact.html"), {
        **view, **chart, **report_review_presentation(state), **report_values(state,view,retry,item.id,None), **report_details(state,retry,item.id,entries),
        "ROLE":escape(state["role"]), "COUNT":guest.spoken_count(state), "ID":item.id,
        "SESSION_META":escape(item.created_at.strftime("%d %b %Y")+" / "+str((state.get("duration_seconds") or 60)//60)+" min mode"),
        "PENDING":"true" if busy else "false", "RETRY":escape(retry,quote=True),
        "META":metadata(f"/guest/report/{item.id}","Full Interview Report",allowed=False),
    })
    return HTMLResponse(content,headers={"Cache-Control":"no-store","Referrer-Policy":"no-referrer"})


@router.get("/guest/history", include_in_schema=False)
def guest_history(request: Request):
    return render_guest_practice(request, progress_view=False)


def guest_progress_page(request: Request):
    return render_guest_practice(request, progress_view=True)


def _account_duration(state):
    seconds=state.get("duration_seconds")
    return f"{seconds//60} min answer time" if seconds in (60,300,900) else "Duration unavailable"


def _progress_insights(entries, comparisons):
    from app.modules.interviews.guest_progress import comparison_key
    from collections import Counter
    anchor=next((entry for entry in entries if entry[0] in comparisons),None)
    trend='<p>Repeat an identical, completed reference interview to see a comparable score trend.</p>'
    if anchor:
        key=comparison_key(anchor[2],anchor[3],anchor[4])
        group=[entry for entry in entries if key is not None and comparison_key(entry[2],entry[3],entry[4])==key]
        times=Counter(entry[1] for entry in group)
        group=sorted((entry for entry in group if times[entry[1]]==1),key=lambda entry:entry[1])[-6:]
        if len(group)>=2:
            title=escape(anchor[3]["role"])+" / "+escape(_account_duration(anchor[3]))
            bars=[]
            for identifier,created,_,state,pending in group:
                value=guest.score_for(state)["value"]
                if value is None:continue
                date=f'<time data-account-time datetime="{created.isoformat()}Z">{created.strftime("%d %b %Y, %H:%M")} UTC</time>'
                bars.append(f'<li><a href="/guest/report/{identifier}">{date}</a><progress max="100" value="{value}" aria-label="Reference coverage {value} out of 100"></progress><b>{value}/100</b></li>')
            trend=f'<p>{title}. Only the same question plan, branch and settings are compared.</p><ol class="ic-account-trend">{"".join(bars)}</ol>'
    latest=next((entry for entry in entries if not entry[4] and guest.score_for(entry[3])["value"] is not None),None)
    insights='<p>Save an assessed interview to see demonstrated and missing reference points.</p>'
    if latest:
        identifier,created,role_id,state,_=latest
        keep=[];revisit=[]
        for row in state["answers"]:
            if row.get("skipped"):continue
            for check in (row.get("coverage") or {}).get("checks",[]):
                target=keep if check.get("detected") else revisit
                label=check.get("label","").strip()
                if label and label not in target:target.append(label)
        def bullets(values,empty):
            return '<ul>'+''.join(f'<li>{escape(v)}</li>' for v in values[:5])+'</ul>' if values else f'<p>{empty}</p>'
        retry=escape(urlencode({**retry_fields(state),"role":role_id,"level":state["level"],"article":state["article"],"duration":state.get("duration_seconds") or 60,"focus":state["focus"],"tracks":",".join(state.get("focus_tracks",[]))}))
        article=state.get("article") if state.get("article") in ARTICLES else "improve-your-answer"
        insights=(f'<p>From your latest scored {escape(state["role"])} practice on <time data-account-time datetime="{created.isoformat()}Z">{created.strftime("%d %b %Y, %H:%M")} UTC</time>. These points describe captured answers, not general ability.</p>'
                  '<div class="ic-account-criteria"><div><h3>Demonstrated reference points</h3>'+bullets(keep,"None recorded in this attempt.")+
                  '</div><div><h3>Reference points to revisit</h3>'+bullets(revisit,"None recorded in this attempt.")+'</div></div>'+
                  f'<div class="g-actions"><a class="g-primary" href="/guest/setup?{retry}">Practice Again</a><a class="g-secondary" href="/guest/report/{identifier}">View Full Report</a><a class="g-secondary" href="/articles/{escape(article)}">Read preparation tip</a></div>')
    return '<section class="ic-account-card" id="account-trend"><h2>Comparable score trend</h2>'+trend+'</section><section class="ic-account-card"><h2>Next practice</h2>'+insights+'</section>'


def render_guest_practice(request: Request, *, progress_view: bool):
    from app.modules.interviews.guest_progress import previous_comparisons

    with request.app.state.session_factory() as db:
        user = guest.user_for(db, request)
        if user is None:
            return RedirectResponse("/login?view=progress" if progress_view else "/login?view=guest-history", status_code=303)
        items = list(db.scalars(select(GuestInterview).join(
            InterviewSession, GuestInterview.claimed_session_id == InterviewSession.id
        ).where(InterviewSession.user_id == user.id).order_by(GuestInterview.created_at.desc())))
        entries = [(item.id, item.created_at, item.category_id, guest.state_of(item), guest.pending(item)) for item in items]
        if not progress_view:
            from .guest_archive import archive_content
            return page("/guest/history", "Interview History", archive_content(entries))
        progress = previous_comparisons(entries)
        rows, scores, role_labels = [], [], {}
        for item, (_, _, _, state, pending) in zip(items, entries):
            score = guest.score_for(state)
            if score["value"] is not None and not pending:
                scores.append(score["value"])
            score_text = f'{score["value"]}/100' if score["value"] is not None else "Not scored"
            label = "Preliminary coverage" if pending and score["value"] is not None else "Review pending" if pending else score["label"]
            comparison = progress.get(item.id)
            if comparison:
                previous, delta = comparison
                change = f"{delta:+d} percentage points" if delta else "No change"
                comparison_text = f"{change} vs previous comparable practice ({previous}/100)."
            else:
                comparison_text = "Comparison available only for matching, completed reference practice."
            retry = escape(urlencode({**retry_fields(state),"role": item.category_id, "level": state["level"], "article": state["article"], "duration": state.get("duration_seconds") or 60, "focus":state["focus"],"tracks":",".join(state.get("focus_tracks",[]))}))
            role_labels[str(item.category_id)] = state["role"]
            rows.append(
                f'<article class="g-card g-history-row" data-history-row data-history-role="{item.category_id}" data-history-duration="{state.get("duration_seconds") or 0}"><div><p class="g-tag"><time data-account-time datetime="{item.created_at.isoformat()}Z">{item.created_at.strftime("%d %b %Y, %H:%M")} UTC</time></p>'
                f'<h3>{escape(state["role"])}</h3><p class="ic-account-history-meta">{escape(LEVELS.get(state["level"], state["level"]))} &middot; {escape(_account_duration(state))} &middot; {guest.spoken_count(state)} answers</p></div>'
                f'<div><strong>{score_text}</strong><p class="g-note">{escape(label)}</p><p class="g-note">{escape(comparison_text)}</p></div>'
                f'<div class="g-actions"><a class="g-primary" href="/guest/report/{item.id}">View Full Report</a>'
                f'<a class="g-secondary" href="/guest/setup?{retry}">Practice Again</a></div></article>'
            )
        name = escape(user.name)
        captured = sum(guest.spoken_count(state) for _, _, _, state, _ in entries)
    title = "My progress" if progress_view else "Practice history"
    intro = ("Track your saved attempts and compare only matching reference plans." if progress_view
             else "Review your saved sessions and try again.")
    nav=('<nav class="ic-account-tabs" aria-label="Account workspace"><a href="/profile/me">My Profile</a>'
         f'<a href="/guest/history" {"aria-current=page" if not progress_view else ""}>Interview History</a><a href="/my-progress" {"aria-current=page" if progress_view else ""}>My Progress</a><a href="/settings">Settings</a></nav>')
    filters=('<div class="ic-account-card"><h2>Find an interview</h2><div class="ic-account-filter">'
             '<label>Search interviews<input id="account-history-search" type="search" placeholder="Search role, date or score..." autocomplete="off"></label>'
             '<label>Target role<select id="account-history-role">'+options([("","All roles"),*sorted(role_labels.items(),key=lambda entry:entry[1])],"")+
             '</select></label><label>Duration<select id="account-history-duration"><option value="">All durations</option><option value="60">1 minute</option><option value="300">5 minutes</option><option value="900">15 minutes</option></select></label></div>'
             '<p id="account-history-results" role="status"></p></div>')
    content = ('<link rel="stylesheet" href="/v2-static/account-workspace.css?v=polish-1"><section class="g-wrap ic-account-workspace g-history"><header class="ic-account-heading"><div>'
               f'<h1>{title}</h1><p>Welcome, {name}. {intro}</p></div>'
               '<a class="g-primary" href="/guest/setup">Start an interview</a></header>'+nav+
               f'<div class="g-grid"><article class="g-card"><p class="g-note">Saved sessions</p><h2>{len(rows)}</h2></article>'
               f'<article class="g-card"><p class="g-note">Scored sessions</p><h2>{len(scores)}</h2></article>'
               f'<article class="g-card"><p class="g-note">Comparable repeat sessions</p><h2>{len(progress)}</h2></article>' + (f'<article class="g-card"><p class="g-note">Captured answers</p><h2>{captured}</h2></article>' if progress_view else "") + '</div>' +
               (_progress_insights(entries,progress) if progress_view else filters)+
               '<h2>Your sessions</h2><p class="g-note">Progress compares identical role, settings, duration and reference question plans. Scores across different plans are not averaged.</p>' + "".join(rows)+
               ('<p id="account-history-empty" hidden>No interviews match these filters.</p>' if rows and not progress_view else
                '<div id="account-history-empty" class="g-card"><h3>No saved practice yet</h3><p>Finish a guest interview and save your report to begin.</p></div>' if not rows else "")+
               '<div class="g-actions"><a class="g-secondary" href="/articles">Interview articles</a><a class="g-secondary" href="/settings">Account settings</a></div>'
               '<details class="ic-account-legacy"><summary>Earlier interview records</summary><div class="g-actions"><a class="g-secondary" href="/interview/history">Earlier role interviews</a><a class="g-secondary" href="/topic-interview/history">Earlier topic interviews</a></div></details></section><script src="/v2-static/account-workspace.js?v=polish-1" defer></script>')
    return page("/my-progress" if progress_view else "/guest/history", "My Progress" if progress_view else "My Interview History", content)
