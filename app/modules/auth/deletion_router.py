"""Verified account-deletion request inbox (local only; never deletes account data)."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from html import escape
from pathlib import Path
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update, func
from app.db.models import User, OTPChallenge, InterviewSession, SupportRequest, utcnow
from app.modules.auth.router import PrivateAuthRoute, db_session, identity_guard
from app.modules.auth.account_router import current_user
from app.modules.auth.otp import MAX_ATTEMPTS, challenge_handle, digest_code
from app.modules.auth.service import resolve_session

router = APIRouter(route_class=PrivateAuthRoute)
PURPOSE = "account_deletion"
ROOT = Path(__file__).resolve().parents[2]

class ConfirmInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: Literal["DELETE"]
    challenge_id: str = Field(pattern=r"^[0-9a-f]{64}$", strict=True)
    code: str = Field(pattern=r"^[0-9]{6}$", strict=True)
    reason: Literal["", "hired", "privacy", "switching", "other"] = ""

def eligible_user(request, db):
    user = current_user(request, db)
    if user.role != "candidate" or user.verified_at is None:
        raise HTTPException(403, "Verified candidate account required")
    return user

def lock_user(db, user):
    row = db.execute(update(User).where(User.id == user.id, User.role == "candidate",
                     User.verified_at.is_not(None)).values(password_hash=User.password_hash))
    if row.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Account changed; sign in again")

def limit(request, operation, user, attempts):
    peer = request.client.host if request.client else "unknown"
    identity_guard(request, operation + "-peer", peer, attempts * 2, 600)
    identity_guard(request, operation, user.email, attempts, 600)

@router.get("/account/delete", response_class=HTMLResponse)
def page(request: Request, db=Depends(db_session)):
    user = resolve_session(db, request.cookies.get("ic_session", ""))
    if user is None:
        return RedirectResponse("/login", status_code=303)
    if user.role != "candidate" or user.verified_at is None:
        raise HTTPException(403, "Verified candidate account required")
    count = db.scalar(select(func.count()).select_from(InterviewSession).where(InterviewSession.user_id == user.id))
    source = (ROOT / "templates" / "account-deletion-exact.html").read_text(encoding="utf-8")
    source = source.replace("{{DELETE_EMAIL}}", escape(user.email)).replace("{{DELETE_RUNS}}", str(count or 0))
    return HTMLResponse(source, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

@router.post("/api/v1/auth/deletion/request-code", status_code=202)
def request_code(request: Request, db=Depends(db_session)):
    user = eligible_user(request, db)
    limit(request, "delete-code", user, 3)
    # The local mailer cannot deliver real email. Only a disposable synthetic
    # account can retrieve its code in browser; never expose other codes.
    preview = getattr(request.app.state, "disposable_guest_preview", False) and user.email.endswith("@example.com")
    from app.integrations.mail import TestMailer
    if isinstance(request.app.state.mailer, TestMailer) and not preview:
        raise HTTPException(503, "Email verification is not configured for this account")
    lock_user(db, user)
    now = utcnow()
    last = db.scalar(select(OTPChallenge).where(OTPChallenge.user_id == user.id,
        OTPChallenge.purpose == PURPOSE).order_by(OTPChallenge.id.desc()).limit(1))
    if last and last.expires_at > now + timedelta(minutes=9):
        db.rollback()
        raise HTTPException(429, "Wait 60 seconds before requesting another code")
    if getattr(request.app.state,"durable_auth_mail",False):
        from app.modules.auth.mail_outbox import issue_mail_challenge
        from app.modules.auth.router import staging_recipient_allowed
        if not staging_recipient_allowed(request,user.email):
            raise HTTPException(503,"Email verification is not configured for this account")
        secret=request.app.state.otp_secret
        cid=issue_mail_challenge(db,user.id,PURPOSE,secret,now=now)
        handle=challenge_handle(secret,user.id,cid)
        db.commit()
        return {"challenge_id":handle,"expires_in":600,"resend_in":60,"delivery":"queued"}
    db.execute(update(OTPChallenge).where(OTPChallenge.user_id == user.id,
        OTPChallenge.purpose == PURPOSE, OTPChallenge.consumed_at.is_(None)).values(consumed_at=now))
    code = f"{secrets.randbelow(1000000):06d}"
    challenge = OTPChallenge(user_id=user.id, purpose=PURPOSE, digest="pending", expires_at=now+timedelta(minutes=10))
    db.add(challenge)
    db.flush()
    secret = request.app.state.otp_secret
    challenge.digest = digest_code(secret, challenge.id, code)
    handle = challenge_handle(secret, user.id, challenge.id)
    db.commit()
    request.app.state.mailer.send_verification(user.email, code)
    result = {"challenge_id": handle, "expires_in": 600, "resend_in": 60, "delivery": "simulated" if preview else "sent"}
    if preview:
        result["preview_code"] = code
    return result

@router.post("/api/v1/auth/deletion/confirm", status_code=202)
def confirm(data: ConfirmInput, request: Request, db=Depends(db_session)):
    user = eligible_user(request, db)
    limit(request, "delete-confirm", user, 10)
    lock_user(db, user)
    now = utcnow()
    row = db.scalar(select(OTPChallenge).where(OTPChallenge.user_id == user.id,
        OTPChallenge.purpose == PURPOSE, OTPChallenge.consumed_at.is_(None),
        OTPChallenge.expires_at > now, OTPChallenge.attempts < MAX_ATTEMPTS)
        .order_by(OTPChallenge.id.desc()).limit(1))
    secret = request.app.state.otp_secret
    if row is None or not hmac.compare_digest(challenge_handle(secret, user.id, row.id), data.challenge_id):
        db.rollback()
        raise HTTPException(400, "Invalid or expired verification code")
    constraints = (OTPChallenge.id == row.id, OTPChallenge.user_id == user.id, OTPChallenge.purpose == PURPOSE,
                   OTPChallenge.consumed_at.is_(None), OTPChallenge.expires_at > now, OTPChallenge.attempts < MAX_ATTEMPTS)
    correct = db.execute(update(OTPChallenge).where(*constraints, OTPChallenge.digest == digest_code(secret, row.id, data.code))
                    .values(consumed_at=now, attempts=OTPChallenge.attempts+1))
    if correct.rowcount != 1:
        db.execute(update(OTPChallenge).where(*constraints).values(attempts=OTPChallenge.attempts+1))
        db.commit()
        raise HTTPException(400, "Invalid or expired verification code")
    # Verified request and challenge consumption commit atomically. There is
    # deliberately no account deletion, revocation or profile mutation here.
    ticket = SupportRequest(id=uuid4().hex, request_key=uuid4().hex, name=user.name,
                            email=user.email, topic="account_deletion",
                            message="Verified permanent account deletion requested. Review required; no data deleted. Reason: " + (data.reason or "not supplied"))
    db.add(ticket)
    db.commit()
    return {"status": "pending_review", "ticket_id": "IC-" + ticket.id.upper()}
