"""Test-only HTTP integration; production activation requires security review."""
from fastapi import APIRouter, Depends, Request, Response, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from app.db.models import User, utcnow
from app.modules.auth.registration import RegistrationInput, register_candidate
from app.modules.auth.otp import issue_code, verify_code
from app.modules.auth.security import verify_password
from app.modules.auth.service import issue_session, resolve_session, revoke_session

router=APIRouter(prefix="/auth")
def db_session(request: Request):
    with request.app.state.session_factory() as db:
        yield db

class VerifyInput(BaseModel):
    email: EmailStr
    challenge_id: int
    code: str = Field(min_length=6,max_length=6)

class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)

@router.post("/register",status_code=202)
def register(data: RegistrationInput, request: Request, db=Depends(db_session)):
    created=register_candidate(db,data)
    if created:
        user=db.scalar(select(User).where(User.email==str(data.email).casefold()))
        cid,code=issue_code(db,user.id,request.app.state.otp_secret)
        db.commit()
        request.app.state.mailer.send_verification(user.email,code)
        # Challenge ID is non-secret; this test interface is not production enabled.
        return {"accepted":True,"challenge_id":cid}
    return {"accepted":True}

@router.post("/verify")
def verify(data: VerifyInput,request: Request,db=Depends(db_session)):
    user=db.scalar(select(User).where(User.email==str(data.email).casefold()))
    valid=user is not None and verify_code(db,user.id,data.challenge_id,data.code,request.app.state.otp_secret)
    if valid:
        db.execute(update(User).where(User.id==user.id).values(verified_at=utcnow()))
    db.commit()
    if not valid:
        raise HTTPException(400,"Invalid or expired verification")
    return {"verified":True}

@router.post("/login")
def login(data: LoginInput,response: Response,db=Depends(db_session)):
    user=db.scalar(select(User).where(User.email==str(data.email).casefold()))
    if user is None or not verify_password(data.password,user.password_hash) or user.verified_at is None:
        raise HTTPException(401,"Invalid credentials or unverified account")
    token=issue_session(db,user)
    db.commit()
    response.set_cookie("ic_session",token,httponly=True,secure=True,samesite="strict",max_age=43200)
    return {"authenticated":True}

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
    return {"authenticated":False}
