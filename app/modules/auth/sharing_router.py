"""Explicit, owner-controlled portfolio sharing; anonymous reads are allowlisted."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, delete
from app.db.models import CandidateWorkspaceProfile, WorkspaceSharedSession, GuestInterview, InterviewSession, User
from app.modules.auth.router import PrivateAuthRoute, db_session, identity_guard
from app.modules.auth.account_router import current_user
from app.modules.auth.service import resolve_session
from app.modules.auth.workspace_router import lock_profile
from app.modules.interviews import guest
from app.modules.interviews.guest_archive import labels_for, mode_for

router=APIRouter(prefix="/auth",route_class=PrivateAuthRoute)
public_router=APIRouter()

def eligible_entries(db,user_id,selected_only=False):
    q=select(GuestInterview).join(InterviewSession,GuestInterview.claimed_session_id==InterviewSession.id).where(
        InterviewSession.user_id==user_id,InterviewSession.status=="completed")
    if selected_only:
        q=q.join(WorkspaceSharedSession,WorkspaceSharedSession.guest_id==GuestInterview.id).where(WorkspaceSharedSession.user_id==user_id)
    rows=[]
    for g in db.scalars(q.order_by(GuestInterview.created_at.desc(),GuestInterview.id)).all():
        s=guest.state_of(g)
        if s.get("finished") and not guest.pending(g):
            rows.append((g.id,g.created_at,g.category_id,s,False))
    return rows

def sharing_payload(db,user):
    p=db.get(CandidateWorkspaceProfile,user.id)
    chosen=set(db.scalars(select(WorkspaceSharedSession.guest_id).where(WorkspaceSharedSession.user_id==user.id)))
    choices=[]
    for sid,date,_,state,_ in eligible_entries(db,user.id):
        role,focus=labels_for(state)
        choices.append({"id":sid,"role":role,"focus":focus,"date":date.strftime("%d %b %Y"),"mode":mode_for(state)[1],"score":guest.score_for(state)["value"],"selected":sid in chosen})
    return {"enabled":bool(p and p.public_enabled),"handle":p.handle if p else None,"sessions":choices}

class SharingInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    enabled:bool=Field(strict=True)
    session_ids:list[str]=Field(max_length=30)

@router.get("/workspace-sharing")
def get_sharing(request:Request,db=Depends(db_session)):
    return sharing_payload(db,current_user(request,db))

@router.post("/workspace-sharing")
def save_sharing(data:SharingInput,request:Request,db=Depends(db_session)):
    user=current_user(request,db)
    identity_guard(request,"workspace-sharing",user.email,15,300)
    p=lock_profile(db,user)
    chosen=set(data.session_ids)
    if data.enabled and (len(chosen)!=len(data.session_ids) or not chosen.issubset({x[0] for x in eligible_entries(db,user.id)})):
        raise HTTPException(422,"Only your own completed, reviewed sessions can be shared.")
    if data.enabled and not p.handle:
        # Generate a public alias only on explicit publication; never use email or private data.
        import re
        from secrets import token_hex
        stem=re.sub(r"[^a-z0-9]+","-",user.name.lower()).strip("-")[:14].rstrip("-") or "candidate"
        for _ in range(5):
            handle=stem+"-"+token_hex(8)
            if db.scalar(select(CandidateWorkspaceProfile.user_id).where(CandidateWorkspaceProfile.handle==handle)) is None:
                p.handle=handle
                break
        else:raise HTTPException(409,"Could not create your username. Try again.")
    db.execute(delete(WorkspaceSharedSession).where(WorkspaceSharedSession.user_id==user.id))
    p.public_enabled=data.enabled
    if data.enabled:db.add_all(WorkspaceSharedSession(user_id=user.id,guest_id=sid) for sid in chosen)
    db.commit()
    return sharing_payload(db,user)

def visible_profile(db,handle):
    import re
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,30}[a-z0-9]",handle):raise HTTPException(404,"Profile unavailable")
    row=db.execute(select(CandidateWorkspaceProfile.user_id,CandidateWorkspaceProfile.handle,User.name).join(User,User.id==CandidateWorkspaceProfile.user_id).where(
        CandidateWorkspaceProfile.handle==handle,CandidateWorkspaceProfile.public_enabled.is_(True),User.verified_at.is_not(None))).one_or_none()
    if row is None:raise HTTPException(404,"Profile unavailable")
    return row

@public_router.get("/u/{handle}",response_class=HTMLResponse)
def view_profile(handle:str,request:Request,db=Depends(db_session)):
    user_id,public_handle,name=visible_profile(db,handle)
    from app.public_candidate_profile import render_public_profile
    return render_public_profile(name,public_handle,eligible_entries(db,user_id,True),False)

@public_router.get("/u/{handle}/image/{kind}")
def profile_image(handle:str,kind:Literal["avatar","cover"],db=Depends(db_session)):
    # Images are private regardless of whether the activity page is public.
    raise HTTPException(404,"Image unavailable",headers={"Cache-Control":"no-store","X-Robots-Tag":"noindex,nofollow,noarchive"})

@public_router.get("/profile/public-preview",response_class=HTMLResponse)
def preview_profile(request:Request,db=Depends(db_session)):
    user=resolve_session(db,request.cookies.get("ic_session",""))
    if user is None:return RedirectResponse("/login?view=profile",status_code=303)
    from app.public_candidate_profile import render_public_profile
    handle=db.scalar(select(CandidateWorkspaceProfile.handle).where(CandidateWorkspaceProfile.user_id==user.id))
    return render_public_profile(user.name,handle,eligible_entries(db,user.id,True),True)


@public_router.get("/profile/me",response_class=HTMLResponse)
def owner_profile(request:Request,db=Depends(db_session)):
    user=resolve_session(db,request.cookies.get("ic_session",""))
    if user is None:return RedirectResponse("/login?view=my-profile",status_code=303,headers={"Cache-Control":"no-store"})
    from app.account_profile_view import render_owner_profile
    from app.modules.auth.security import scoped_avatar_url
    return render_owner_profile(db,user,eligible_entries(db,user.id),getattr(request.app.state,"workspace_media",None),scoped_avatar_url(request.cookies.get("ic_session","")))
