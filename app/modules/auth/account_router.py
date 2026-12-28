"""Private local account management. No public identity, uploads, or production activation."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import update, select
from app.db.models import User, AuthSession, OTPChallenge, Category, CandidatePreference, CandidateWorkspaceProfile, utcnow
from app.modules.auth.router import PrivateAuthRoute, db_session, identity_guard
from app.modules.auth.service import resolve_session
from app.modules.auth.security import verify_password, hash_password, scoped_avatar_url
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

router=APIRouter(prefix="/auth",route_class=PrivateAuthRoute)

def current_user(request,db):
    user=resolve_session(db,request.cookies.get("ic_session",""))
    if user is None:
        raise HTTPException(401,"Authentication required")
    return user

def preference_payload(db,user):
    pref=db.get(CandidatePreference,user.id)
    return {"name":user.name,"email":user.email,"verified":user.verified_at is not None,
            "target_role_id":pref.target_role_id if pref else None,"level":pref.level if pref else None}

class ProfileInput(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    name:str=Field(min_length=2,max_length=120)
    target_role_id:int | None=Field(default=None,gt=0,strict=True)
    level:Literal["student","entry","mid","senior","lead"] | None=None

    @field_validator("name")
    @classmethod
    def clean_name(cls,value):
        if any(ord(c)<32 or ord(c)==127 for c in value):
            raise ValueError("Invalid name")
        return value

class ChangePasswordInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    current_password:str=Field(min_length=1,max_length=72)
    new_password:str=Field(min_length=12,max_length=72)

    @field_validator("new_password")
    @classmethod
    def bytes_limit(cls,value):
        if len(value.encode("utf-8"))>72:
            raise ValueError("Password too long")
        return value

@router.get("/navbar")
def navbar(request:Request, response:Response, db=Depends(db_session)):
    response.headers["Cache-Control"]="no-store"
    user=resolve_session(db,request.cookies.get("ic_session",""))
    if user is None:return {"authenticated":False}
    result={"authenticated":True,"name":user.name,"email":user.email}
    media=getattr(request.app.state,"workspace_media",None)
    if media is not None:
        if "avatar" in media.kinds(db,user.id):result["has_avatar"]=True
    elif db.scalar(select(CandidateWorkspaceProfile.user_id).where(CandidateWorkspaceProfile.user_id==user.id,CandidateWorkspaceProfile.avatar.is_not(None))) is not None:
        result["has_avatar"]=True
    if result.get("has_avatar"):
        result["avatar_url"]=scoped_avatar_url(request.cookies.get("ic_session",""))
    return result

@router.get("/navbar-summary")
def navbar_summary(request:Request,db=Depends(db_session)):
    """Load only when the signed-in account disclosure opens."""
    from app.db.models import GuestInterview, InterviewSession
    from app.modules.interviews import guest
    from app.modules.interviews.guest_archive import matching_group
    from app.modules.interviews.guest_progress import previous_comparisons
    user=current_user(request,db)
    handle=db.scalar(select(CandidateWorkspaceProfile.handle).where(CandidateWorkspaceProfile.user_id==user.id))
    rows=db.scalars(select(GuestInterview).join(InterviewSession,GuestInterview.claimed_session_id==InterviewSession.id)
      .where(InterviewSession.user_id==user.id).order_by(GuestInterview.created_at.desc(),GuestInterview.id)).all()
    entries=[(g.id,g.created_at,g.category_id,guest.state_of(g),guest.pending(g)) for g in rows]
    latest=next((guest.score_for(state)["value"] for _,_,_,state,pending in entries
      if state.get("finished") and not pending and guest.score_for(state)["value"] is not None),None)
    group=matching_group(entries,previous_comparisons(entries))
    scores=[guest.score_for(row[3])["value"] for row in group]
    scores=[value for value in scores if value is not None]
    return {"latest":latest,"growth":scores[-1]-scores[0] if len(scores)>=2 else None,"runs":len(entries),"handle":handle}


@router.get("/profile")
def get_profile(request:Request,db=Depends(db_session)):
    return preference_payload(db,current_user(request,db))

@router.post("/profile")
def save_profile(data:ProfileInput,request:Request,db=Depends(db_session)):
    user=current_user(request,db)
    identity_guard(request,"profile",user.email,20,300)
    if data.target_role_id is not None:
        role=db.get(Category,data.target_role_id)
        if role is None or role.slug not in GUEST_ROLE_NAMES:
            raise HTTPException(422,"Choose a supported target role")
    # Serialize account preference writes with the user row; never take a target
    # user ID or privilege role from input.
    changed=db.execute(update(User).where(User.id==user.id,User.verified_at.is_not(None)).values(name=data.name))
    if changed.rowcount!=1:
        db.rollback();raise HTTPException(409,"Account changed. Sign in and retry.")
    pref=db.get(CandidatePreference,user.id)
    if pref is None:
        pref=CandidatePreference(user_id=user.id);db.add(pref)
    pref.target_role_id=data.target_role_id
    pref.level=data.level
    db.commit()
    db.refresh(user)
    return preference_payload(db,user)

@router.post("/change-password")
def change_password(data:ChangePasswordInput,request:Request,response:Response,db=Depends(db_session)):
    user=current_user(request,db)
    identity_guard(request,"change-password",user.email,5,300)
    original=user.password_hash
    if not verify_password(data.current_password,original):
        raise HTTPException(400,"Current password is incorrect")
    if data.new_password==data.current_password:
        raise HTTPException(422,"Choose a different password")
    digest=hash_password(data.new_password)
    changed=db.execute(update(User).where(User.id==user.id,User.password_hash==original,User.verified_at.is_not(None))
        .values(password_hash=digest).execution_options(synchronize_session=False))
    if changed.rowcount!=1:
        db.rollback();raise HTTPException(409,"Credentials changed. Sign in again.")
    now=utcnow()
    db.execute(update(AuthSession).where(AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None)).values(revoked_at=now))
    db.execute(update(OTPChallenge).where(OTPChallenge.user_id==user.id,OTPChallenge.purpose.in_(("password_reset","account_deletion")),OTPChallenge.consumed_at.is_(None)).values(consumed_at=now))
    db.commit()
    response.delete_cookie("ic_session",secure=True,httponly=True,samesite="strict")
    response.delete_cookie("ic_guest",path="/",secure=True,httponly=True,samesite="strict")
    return {"changed":True,"authenticated":False}
