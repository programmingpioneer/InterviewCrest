"""Candidate-owned history using saved interview plans and evaluations."""
from html import escape
from pathlib import Path
import re

from fastapi.responses import HTMLResponse
from sqlalchemy import select

from app.db.models import AdaptiveInterview, Category, Evaluation, GuestInterview, InterviewSession
from app.modules.learning.lessons import LESSONS
from .router import plan
from app.modules.evaluation.reference import load_report

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
STATUS = {"created": "Ready to start", "in_progress": "In progress", "submitted": "Submitted",
          "evaluating": "Evaluating", "completed": "Completed", "evaluation_failed": "Evaluation unavailable"}


def fill(template, values):
    return re.sub(r"{{([A-Z_]+)}}", lambda match: str(values[match[1]]), template)


def history_page(db, user, kind_filter="role", *, canonical=False):
    rows = db.execute(
        select(InterviewSession, Category.name, Evaluation.score, AdaptiveInterview.provider)
        .join(Category, Category.id == InterviewSession.category_id)
        .outerjoin(Evaluation, (Evaluation.session_id == InterviewSession.id) & (Evaluation.version == 1))
        .outerjoin(AdaptiveInterview, AdaptiveInterview.session_id == InterviewSession.id)
        .where(InterviewSession.user_id == user.id)
        .order_by(InterviewSession.created_at.desc(), InterviewSession.id.desc())
    )
    template = (TEMPLATES / "history-row.html").read_text(encoding="utf-8")
    cards, scores = [], []
    topics = roles = finished = 0
    for session, category, score, provider in rows:
        saved = plan(session)
        key = saved.get("topic")
        kind = "topic" if key else "role" if saved.get("practice") == "role" else "other"
        if kind != kind_filter:continue
        title = LESSONS.get(key, {}).get("title", key) if key else saved.get("role") or category
        topics += kind == "topic"
        roles += kind == "role"
        active = session.status in ("created", "in_progress")
        ready = bool(saved and session.status == "submitted") or session.status == "completed"
        finished += ready
        if provider == "fixture" or session.status != "completed":
            score = None
        guest_report = saved.get("guest_report")
        if guest_report:
            from .guest import score_for, state_of
            guest_session = db.get(GuestInterview, guest_report)
            score = score_for(state_of(guest_session))["value"] if guest_session else None
        elif saved and ready and kind in ("topic","role"):
            reference = load_report(db,session)
            score = reference["score"] if reference else None
        if score is not None:
            scores.append((score, title))
        mode = {"topic":"Topic interview", "role":"Role interview", "other":"Offline adaptive practice" if provider else "Scripted practice"}[kind]
        target = "room" if active else "results"
        action = "Start session" if session.status == "created" else "Resume session" if active else "View report" if ready else "View status"
        prefix=f"/{kind}-interview" if canonical else "/interview"
        target_path=f"{prefix}/{'room' if active else 'reports' if canonical else 'results'}/{session.id}"
        retry = (f"/topic-interview?topic={key}" if canonical else f"/interview/setup?topic={key}") if key in LESSONS else (f"/role-interview?role={session.category_id}" if canonical else f"/interview/setup?role={session.category_id}")
        if guest_report:
            target_path=f"/guest/report/{guest_report}"
            retry=f"/guest/setup?role={session.category_id}"
        cards.append(fill(template, {
            "TITLE": escape(title), "STATUS": "Report ready" if saved and ready else STATUS[session.status],
            "DATE": session.created_at.strftime("%b %d, %Y").upper(), "TIME": session.created_at.strftime("%H:%M"),
            "DETAIL": escape(f"{mode} · {session.level.title()}"), "KIND": kind,
            "STATUS_CLASS": "bg-success-container text-on-success-container" if ready else "bg-light-surface-container text-light-on-surface",
            "SCORE_LABEL": "Practice score" if guest_report else "Reference coverage" if kind in ("topic","role") else "Score",
            "SCORE": f"{score}/100", "HIDE_SCORE": "hidden" if score is None else "",
            "TARGET": target_path, "ACTION": action,
            "RETRY": escape(retry), "HIDE_RETRY": "" if ready and kind in ("topic","role") else "hidden",
        }))
    values = {
        "TOTAL": len(cards), "FINISHED": finished, "TOPICS": topics, "ROLES": roles,
        "AVG": round(sum(value for value,_ in scores)/len(scores)) if scores else "—",
        "BEST": max(scores)[0] if scores else "—", "BEST_TITLE": escape(max(scores)[1]) if scores else "No scored sessions",
        "SCORE_NOTE": f"{len(scores)} scored sessions" if scores else "No scored sessions",
        "NAME": escape(user.name), "INITIALS": escape("".join(word[0] for word in user.name.split()[:2])),
        "ROWS": "".join(cards), "EMPTY_HIDDEN": "hidden" if cards else "",
        "EMPTY_TITLE": "No matching interviews" if cards else "Your interview history is empty",
        "EMPTY_BODY": "Try another search or filter." if cards else "Your practice sessions and reports will appear here.",
    }
    return HTMLResponse(fill((TEMPLATES/"interview-history.html").read_text(encoding="utf-8"), values),
                        headers={"Cache-Control":"no-store"})
