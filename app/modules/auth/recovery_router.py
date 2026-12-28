"""Local recovery endpoints; production delivery is not enabled."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from sqlalchemy import select
from app.db.models import User
from app.modules.auth.router import db_session, identity_guard, PrivateAuthRoute, staging_recipient_allowed
from app.modules.auth.recovery import issue_reset, reset_password

router = APIRouter(prefix="/auth",route_class=PrivateAuthRoute)

class ForgotInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr

class ResetInput(ForgotInput):
    token: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=12, max_length=72)

    @field_validator("password")
    @classmethod
    def check_bytes(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password too long")
        return value

@router.post("/forgot", status_code=202)
def forgot(data: ForgotInput, request: Request, db=Depends(db_session)):
    identity_guard(request,"forgot",data.email,3,900)
    if not staging_recipient_allowed(request,data.email):
        return {"accepted":True}
    user = db.scalar(select(User).where(User.email == str(data.email).casefold(), User.verified_at.is_not(None)))
    if user is not None:
        if getattr(request.app.state,"durable_auth_mail",False):
            if user.role=="candidate":
                from app.modules.auth.mail_outbox import issue_mail_challenge
                issue_mail_challenge(db,user.id,"password_reset",request.app.state.otp_secret)
                db.commit()
        else:
            token = issue_reset(db, user.id)
            db.commit()
            request.app.state.mailer.send_reset(user.email, token)
    return {"accepted": True}

@router.post("/reset")
def reset(data: ResetInput, request: Request, db=Depends(db_session)):
    identity_guard(request,"reset",data.email,5,900)
    user = db.scalar(select(User).where(User.email == str(data.email).casefold(), User.verified_at.is_not(None)))
    if user is None or not reset_password(db, user.id, data.token, data.password):
        db.rollback()
        raise HTTPException(400, "Invalid or expired reset request")
    db.commit()
    return {"reset": True}
