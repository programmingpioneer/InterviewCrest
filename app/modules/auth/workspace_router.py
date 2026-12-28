"""Owner-only account workspace APIs. Profile visibility remains private."""
from io import BytesIO
import re
from secrets import compare_digest
from typing import Literal
from urllib.parse import urlsplit
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from app.db.models import CandidatePreference, CandidateWorkspaceProfile, User, AuthSession, Category, utcnow
from app.modules.auth.router import PrivateAuthRoute, db_session, identity_guard
from app.modules.auth.account_router import ProfileInput, current_user, preference_payload
from app.modules.auth.security import token_digest, avatar_scope
from app.integrations.staging_media import MediaError
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

router=APIRouter(prefix="/auth",route_class=PrivateAuthRoute)
FIELDS=("handle","headline","location","bio","linkedin","github","portfolio","twitter","domains","weekly_goal","prep_focus","duration")
DEFAULTS={k:"" for k in FIELDS}
DEFAULTS.update(weekly_goal=0,duration=900)

def workspace_payload(db,user,media=None):
    profile=db.get(CandidateWorkspaceProfile,user.id)
    result=preference_payload(db,user)
    result.update({key:(getattr(profile,key) if getattr(profile,key) is not None else "") if profile else DEFAULTS[key] for key in FIELDS})
    kinds=media.kinds(db,user.id) if media is not None else None
    result.update(public_enabled=bool(profile and profile.public_enabled),
        has_avatar=("avatar" in kinds if kinds is not None else bool(profile and profile.avatar)),
        has_cover=("cover" in kinds if kinds is not None else bool(profile and profile.cover)))
    return result

def lock_profile(db,user):
    changed=db.execute(update(User).where(User.id==user.id,User.verified_at.is_not(None)).values(name=User.name))
    if changed.rowcount!=1:
        db.rollback();raise HTTPException(409,"Account changed. Sign in again.")
    profile=db.get(CandidateWorkspaceProfile,user.id)
    if profile is None:
        profile=CandidateWorkspaceProfile(user_id=user.id)
        db.add(profile)
    return profile

class WorkspaceInput(ProfileInput):
    handle:str=Field(default="",max_length=32)
    headline:str=Field(default="",max_length=160)
    location:str=Field(default="",max_length=120)
    bio:str=Field(default="",max_length=1500)
    linkedin:str=Field(default="",max_length=500)
    github:str=Field(default="",max_length=500)
    portfolio:str=Field(default="",max_length=500)
    twitter:str=Field(default="",max_length=32)
    domains:str=Field(default="",max_length=200)
    weekly_goal:int=Field(default=0,ge=0,le=14,strict=True)
    prep_focus:str=Field(default="",max_length=300)
    duration:Literal[60,300,900]=900

    @field_validator("handle")
    @classmethod
    def valid_handle(cls,v):
        v=v.lower()
        if v and not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,30}[a-z0-9]",v):
            raise ValueError("Use 3–32 letters, numbers, dots, underscores or hyphens")
        return v

    @field_validator("headline","location","bio","domains","prep_focus")
    @classmethod
    def safe_text(cls,v):
        if any(ord(c)<32 and c not in "\n\t" or ord(c)==127 for c in v):
            raise ValueError("Invalid text")
        return v

    @field_validator("linkedin","github","portfolio")
    @classmethod
    def valid_url(cls,v,info):
        if not v:return v
        try:
            p=urlsplit(v)
            if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443) or any(c.isspace() or ord(c)<32 for c in v):
                raise ValueError
            required={"linkedin":{"linkedin.com","www.linkedin.com"},"github":{"github.com","www.github.com"}}.get(info.field_name)
            if required and p.hostname.lower() not in required:raise ValueError
        except ValueError:raise ValueError("Enter a valid HTTPS link")
        return v

    @field_validator("twitter")
    @classmethod
    def valid_social(cls,v):
        v=v.removeprefix("@")
        if v and not re.fullmatch(r"[A-Za-z0-9_]{1,15}",v):raise ValueError("Enter a valid X username")
        return v

@router.get("/workspace-profile")
def get_workspace(request:Request,db=Depends(db_session)):
    return workspace_payload(db,current_user(request,db),getattr(request.app.state,"workspace_media",None))

@router.post("/workspace-profile")
def save_workspace(data:WorkspaceInput,request:Request,db=Depends(db_session)):
    user=current_user(request,db)
    identity_guard(request,"workspace-profile",user.email,20,300)
    if data.target_role_id is not None:
        role=db.get(Category,data.target_role_id)
        if role is None or role.slug not in GUEST_ROLE_NAMES:raise HTTPException(422,"Choose a supported target role")
    profile=lock_profile(db,user)
    if profile.public_enabled and profile.handle!=data.handle:
        raise HTTPException(409,"Make your profile private before changing its public handle.")
    user.name=data.name
    pref=db.get(CandidatePreference,user.id)
    if pref is None:
        pref=CandidatePreference(user_id=user.id);db.add(pref)
    pref.target_role_id=data.target_role_id;pref.level=data.level
    for key in FIELDS:setattr(profile,key,getattr(data,key) or None if key=="handle" else getattr(data,key))
    try:db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,"That handle is already reserved.")
    return workspace_payload(db,user,getattr(request.app.state,"workspace_media",None))

class DurationInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    duration:Literal[60,300,900]

@router.post("/workspace-duration")
def save_duration(data:DurationInput,request:Request,db=Depends(db_session)):
    user=current_user(request,db);identity_guard(request,"workspace-duration",user.email,30,300)
    profile=lock_profile(db,user);profile.duration=data.duration;db.commit()
    return {"duration":profile.duration}

def encode_photo(data,kind):
    from PIL import Image, ImageOps, UnidentifiedImageError
    if not data or len(data)>4*1024*1024:raise HTTPException(422,"Choose a JPG, PNG or WebP up to 4 MB.")
    try:
        with Image.open(BytesIO(data)) as image:
            if image.format not in {"JPEG","PNG","WEBP"} or image.width*image.height>16_000_000 or getattr(image,"n_frames",1)!=1:
                raise ValueError
            image.verify()
        with Image.open(BytesIO(data)) as image:
            image=ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((512,512) if kind=="avatar" else (1600,650),Image.Resampling.LANCZOS)
            buf=BytesIO();image.save(buf,"WEBP",quality=84,method=4)
            result=buf.getvalue()
            if len(result)>512*1024:raise ValueError
            return result
    except (ValueError,OSError,UnidentifiedImageError,Image.DecompressionBombError):
        raise HTTPException(422,"Invalid or unsupported image. Choose a JPG, PNG or WebP up to 4 MB.")

@router.post("/workspace-image/{kind}")
def upload_photo(kind:Literal["avatar","cover"],request:Request,data:bytes=Body(media_type="application/octet-stream"),db=Depends(db_session)):
    user=current_user(request,db);identity_guard(request,"workspace-image-"+kind,user.email,8,300)
    if request.headers.get("content-type","").split(";",1)[0] not in {"image/jpeg","image/png","image/webp","application/octet-stream"}:
        raise HTTPException(422,"Only JPG, PNG or WebP images are accepted.")
    clean=encode_photo(data,kind)
    media=getattr(request.app.state,"workspace_media",None)
    if media is not None:
        user_id=user.id;db.rollback()
        try:media.upload(user_id,kind,clean)
        except MediaError:raise HTTPException(503,"Image storage is temporarily unavailable.") from None
    elif getattr(request.app.state,"durable_auth_mail",False):
        raise HTTPException(503,"Image storage is temporarily unavailable.")
    else:
        profile=lock_profile(db,user);setattr(profile,kind,clean);db.commit()
    return {"kind":kind,"saved":True}

@router.get("/workspace-image/{kind}")
def get_photo(kind:Literal["avatar","cover"],request:Request,db=Depends(db_session)):
    user=current_user(request,db)
    # Reject stale document requests after cookie/session changes; never authenticate with scope.
    scope=request.query_params.get("scope")
    if kind=="avatar" and scope is not None and (not re.fullmatch(r"[0-9a-f]{32}",scope) or not compare_digest(scope,avatar_scope(request.cookies.get("ic_session","")))):
        raise HTTPException(404,"No saved image.")
    media=getattr(request.app.state,"workspace_media",None)
    if media is not None:
        user_id=user.id;db.rollback()
        try:data=media.read(user_id,kind)
        except MediaError:raise HTTPException(503,"Image storage is temporarily unavailable.") from None
    elif getattr(request.app.state,"durable_auth_mail",False):
        raise HTTPException(503,"Image storage is temporarily unavailable.")
    else:
        profile=db.get(CandidateWorkspaceProfile,user.id)
        data=getattr(profile,kind) if profile else None
    if data is None:raise HTTPException(404,"No saved image.")
    return Response(data,media_type="image/webp",headers={"Cache-Control":"no-store"})

@router.delete("/workspace-image/{kind}")
def remove_photo(kind:Literal["avatar","cover"],request:Request,db=Depends(db_session)):
    user=current_user(request,db);identity_guard(request,"workspace-image-"+kind,user.email,8,300)
    media=getattr(request.app.state,"workspace_media",None)
    if media is not None:
        user_id=user.id;db.rollback()
        try:media.remove(user_id,kind)
        except MediaError:raise HTTPException(503,"Image storage is temporarily unavailable.") from None
    elif getattr(request.app.state,"durable_auth_mail",False):
        raise HTTPException(503,"Image storage is temporarily unavailable.")
    else:
        profile=lock_profile(db,user);setattr(profile,kind,None);db.commit()
    return {"removed":True}

def sessions_payload(db,user,request):
    current=token_digest(request.cookies.get("ic_session",""))
    sessions=db.scalars(select(AuthSession).where(AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None),AuthSession.expires_at>utcnow()).order_by(AuthSession.expires_at.desc())).all()
    return {"sessions":[{"id":s.id,"current":s.token_digest==current,"expires_at":s.expires_at.isoformat()+"Z"} for s in sessions]}

@router.get("/workspace-sessions")
def list_sessions(request:Request,db=Depends(db_session)):
    return sessions_payload(db,current_user(request,db),request)

class RevokeInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    session_id:int=Field(gt=0,strict=True)

@router.post("/workspace-sessions/revoke")
def revoke_one(data:RevokeInput,request:Request,db=Depends(db_session)):
    user=current_user(request,db);identity_guard(request,"workspace-session-revoke",user.email,10,300)
    row=db.get(AuthSession,data.session_id)
    if row is None or row.user_id!=user.id:raise HTTPException(404,"Session unavailable.")
    if row.token_digest==token_digest(request.cookies.get("ic_session","")):raise HTTPException(422,"Use Sign Out for your current session.")
    db.execute(update(AuthSession).where(AuthSession.id==row.id,AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
    db.commit();return sessions_payload(db,user,request)

@router.post("/workspace-sessions/revoke-others")
def revoke_others(request:Request,db=Depends(db_session)):
    user=current_user(request,db);identity_guard(request,"workspace-session-revoke-others",user.email,5,300)
    db.execute(update(AuthSession).where(AuthSession.user_id==user.id,AuthSession.revoked_at.is_(None),
        AuthSession.token_digest!=token_digest(request.cookies.get("ic_session",""))).values(revoked_at=utcnow()))
    db.commit();return sessions_payload(db,user,request)
