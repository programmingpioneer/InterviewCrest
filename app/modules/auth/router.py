"""Test-only HTTP integration; production activation requires security review."""
import secrets
import hmac
from datetime import timedelta
from fastapi import APIRouter, Depends, Request, Response, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select, update
from app.db.models import User, OTPChallenge, MailOutboxJob, utcnow
from app.modules.auth.registration import RegistrationInput, register_candidate
from app.modules.auth.otp import issue_code, verify_handle, challenge_handle
from app.modules.auth.security import verify_password, hash_password, token_digest
from app.modules.auth.service import issue_session, resolve_session, revoke_session

from fastapi.routing import APIRoute
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class PrivateAuthRoute(APIRoute):
    """Never echo submitted credentials, OTPs, reset tokens or their inputs."""
    def get_route_handler(self):
        handler=super().get_route_handler()

        async def guarded(request):
            try:
                return await handler(request)
            except RequestValidationError:
                return JSONResponse({"detail":"Invalid account details"},
                                    status_code=422,headers={"Cache-Control":"no-store"})
        return guarded


router=APIRouter(prefix="/auth",route_class=PrivateAuthRoute)
# A non-account hash ensures an unknown email follows the same bcrypt check path.
DUMMY_HASH=hash_password("nonexistent-account-dummy-only")

def identity_guard(request, operation, email, limit, window):
    limiter=getattr(request.app.state,"auth_identity_limiter",None)
    if limiter and not limiter.allow((operation,token_digest(str(email).casefold())),limit,window):
        raise HTTPException(429,"Too many requests",headers={"Retry-After":str(window)})

def staging_recipient_allowed(request,email):
    if not getattr(request.app.state,"durable_auth_mail",False):
        return True
    if getattr(request.app.state,"staging_open_registration",False):return True
    return str(email).casefold() in request.app.state.staging_recipients


def db_session(request: Request):
    with request.app.state.session_factory() as db:
        yield db

class VerificationChallengeInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    email: EmailStr
    challenge_id: str = Field(pattern=r"^[0-9a-f]{64}$",min_length=64,max_length=64,strict=True)


class VerifyInput(VerificationChallengeInput):
    code: str = Field(pattern=r"^[0-9]{6}$")

class LoginInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(max_length=72)
    remember_me: bool = True

@router.post("/register",status_code=202)
def register(data: RegistrationInput, request: Request, db=Depends(db_session)):
    identity_guard(request,"register",data.email,4,900)
    if not staging_recipient_allowed(request,data.email):
        return {"accepted":True,"challenge_id":secrets.token_hex(32),"expires_in":600}
    # The mailbox owner may replace abandoned/unverified credentials.
    # Hold the guarded user write lock through OTP replacement and commit.
    eligible=register_candidate(db,data,renew_pending=True)
    result={"accepted":True,"challenge_id":secrets.token_hex(32),"expires_in":600}
    if not eligible:
        return result
    user=db.scalar(select(User).where(User.email==str(data.email).casefold()))
    if user is None or user.verified_at is not None or user.role!="candidate":
        db.rollback()
        return result
    durable=getattr(request.app.state,"durable_auth_mail",False)
    if durable:
        from app.modules.auth.mail_outbox import issue_mail_challenge
        cid=issue_mail_challenge(db,user.id,"verify",request.app.state.otp_secret)
        code=None
    else:
        cid,code=issue_code(db,user.id,request.app.state.otp_secret)
    result["challenge_id"]=challenge_handle(request.app.state.otp_secret,user.id,cid)
    db.commit()
    if not durable:
        request.app.state.mailer.send_verification(user.email,code)
        if getattr(request.app.state,"disposable_guest_preview",False) and user.email.endswith("@example.com"):
            result["preview_code"]=code
    return result



def pending_verification(db, email, handle, secret, *, lock=False):
    """Resolve only the latest unconsumed, recent challenge for this mailbox."""
    email = str(email).casefold()
    eligible = (User.email == email, User.verified_at.is_(None), User.role == "candidate")
    if lock:
        guarded = db.execute(update(User).where(*eligible).values(password_hash=User.password_hash))
        if guarded.rowcount != 1:
            return None, None
    user = db.scalar(select(User).where(*eligible))
    if user is None:
        return None, None
    challenge = db.scalar(select(OTPChallenge).where(OTPChallenge.user_id == user.id,
        OTPChallenge.purpose == "verify").order_by(OTPChallenge.id.desc()).limit(1))
    if (challenge is None or challenge.consumed_at is not None
        or challenge.expires_at < utcnow() - timedelta(days=1)
        or not hmac.compare_digest(challenge_handle(secret, user.id, challenge.id), handle)):
        return None, None
    return user, challenge


@router.post("/resend-verification", status_code=202)
def resend_verification(data: VerificationChallengeInput, request: Request, response: Response,
                        db=Depends(db_session)):
    # Share the registration budget so switching endpoints cannot evade it.
    identity_guard(request, "register", data.email, 4, 900)
    secret = request.app.state.otp_secret
    if not staging_recipient_allowed(request, data.email):
        raise HTTPException(400, "Invalid verification request")
    user, prior = pending_verification(db, data.email, data.challenge_id, secret, lock=True)
    if user is None:
        db.rollback()
        raise HTTPException(400, "Invalid verification request")
    durable = getattr(request.app.state, "durable_auth_mail", False)
    result = {"expires_in": 600, "delivery": "queued"}
    if durable:
        from app.modules.auth.mail_outbox import issue_mail_challenge
        cid = issue_mail_challenge(db, user.id, "verify", secret)
    else:
        from app.integrations.mail import TestMailer
        cid, code = issue_code(db, user.id, secret)
        try:
            request.app.state.mailer.send_verification(user.email, code)
        except Exception:
            db.rollback()
            raise HTTPException(503, "Verification delivery unavailable")
        simulated = isinstance(request.app.state.mailer, TestMailer)
        result["delivery"] = "simulated" if simulated else "sent"
        if simulated and getattr(request.app.state, "disposable_guest_preview", False) and user.email.endswith("@example.com"):
            result["preview_code"] = code
    result["challenge_id"] = challenge_handle(secret, user.id, cid)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/verification-delivery")
def verification_delivery(data: VerificationChallengeInput, request: Request, response: Response,
                          db=Depends(db_session)):
    # The opaque handle is the capability for observing this one mail job.
    identity_guard(request, "verification-delivery", data.email, 20, 300)
    if not getattr(request.app.state, "durable_auth_mail", False) or not staging_recipient_allowed(request, data.email):
        raise HTTPException(400, "Invalid verification request")
    _, challenge = pending_verification(db, data.email, data.challenge_id, request.app.state.otp_secret)
    if challenge is None:
        raise HTTPException(400, "Invalid verification request")
    status = db.scalar(select(MailOutboxJob.status).where(MailOutboxJob.challenge_id == challenge.id))
    if status is None:
        raise HTTPException(400, "Invalid verification request")
    response.headers["Cache-Control"] = "no-store"
    return {"delivery": "sent" if status == "sent" else
            "queued" if status in {"pending", "leased"} else "failed"}


@router.post("/verify")
def verify(data: VerifyInput,request: Request,db=Depends(db_session)):
    identity_guard(request,"verify",data.email,10,600)
    # Serialize with pending-registration renewal using the same user-first
    # lock order. Only the challenge for the current pending credentials may
    # verify the account; a prior handle can never approve a later password.
    email=str(data.email).casefold()
    guarded=db.execute(update(User).where(User.email==email,
        User.verified_at.is_(None),User.role=="candidate").values(password_hash=User.password_hash))
    user=db.scalar(select(User).where(User.email==email)) if guarded.rowcount==1 else None
    valid=user is not None and verify_handle(db,user.id,data.challenge_id,data.code,request.app.state.otp_secret)
    if valid:
        db.execute(update(User).where(User.id==user.id,User.verified_at.is_(None)).values(verified_at=utcnow()))
        from app.modules.auth.signup_identity import initialize_handle
        initialize_handle(db,user)
        if getattr(request.app.state,"durable_auth_mail",False):
            from app.modules.auth.mail_worker import queue_welcome
            queue_welcome(db,user.id)
    db.commit()
    if not valid:
        raise HTTPException(400,"Invalid or expired verification")
    return {"verified":True}

@router.post("/login")
def login(data: LoginInput,response: Response,request: Request,db=Depends(db_session)):
    identity_guard(request,"login",data.email,5,300)
    user=db.scalar(select(User).where(User.email==str(data.email).casefold()))
    matches=verify_password(data.password,user.password_hash if user else DUMMY_HASH)
    if user is None or not matches or user.verified_at is None:
        raise HTTPException(401,"Invalid credentials or unverified account")
    try:
        token=issue_session(db,user,expected_password_hash=user.password_hash)
    except ValueError:
        db.rollback()
        raise HTTPException(401,"Invalid credentials or unverified account")
    # Re-login rotates and invalidates this browser's prior token; other
    # legitimate independent device sessions remain active.
    revoke_session(db,request.cookies.get("ic_session",""))
    db.commit()
    response.set_cookie("ic_session",token,httponly=True,secure=True,samesite="strict",max_age=43200 if data.remember_me else None)
    return {"authenticated":True}

@router.get("/session-status")
def session_status(request: Request, response: Response, db=Depends(db_session)):
    """Public navbar: verify session without exposing identity or treating guests as errors."""
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": resolve_session(db, request.cookies.get("ic_session", "")) is not None}


@router.get("/me")
def me(request: Request,db=Depends(db_session)):
    user=resolve_session(db,request.cookies.get("ic_session",""))
    if user is None:
        raise HTTPException(401,"Authentication required")
    return {"id":user.id,"name":user.name,"role":user.role}

@router.post("/logout")
def logout(request: Request,response: Response,db=Depends(db_session)):
    revoke_session(db,request.cookies.get("ic_session",""))
    db.commit()
    response.delete_cookie("ic_session",secure=True,httponly=True,samesite="strict")
    # Explicit sign-out also detaches unclaimed guest work from this browser.
    response.delete_cookie("ic_guest",path="/",secure=True,httponly=True,samesite="strict")
    return {"authenticated":False}
