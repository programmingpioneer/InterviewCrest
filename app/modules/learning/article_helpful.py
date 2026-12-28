"""Real guide helpful counts; account-authenticated idempotent reactions."""
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func, delete, update
from app.db.models import ArticleHelpful, User
from app.modules.auth.router import db_session, identity_guard, PrivateAuthRoute
from app.modules.auth.service import resolve_session
from app.modules.auth.account_router import current_user
from app.modules.interviews.guest_content import ARTICLES

router=APIRouter(prefix="/articles",route_class=PrivateAuthRoute)

def valid(slug):
    if slug not in ARTICLES:raise HTTPException(404,"Article unavailable")

def payload(db,slug,user):
    count=db.scalar(select(func.count()).select_from(ArticleHelpful).where(ArticleHelpful.slug==slug))
    return {"count":count,"helpful":bool(user and db.get(ArticleHelpful,(slug,user.id))),"authenticated":user is not None}

class HelpfulInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    helpful:bool=Field(strict=True)

@router.get("/{slug}/helpful")
def get_helpful(slug:str,request:Request,db=Depends(db_session)):
    valid(slug)
    user=resolve_session(db,request.cookies.get("ic_session",""))
    return payload(db,slug,user)

@router.post("/{slug}/helpful")
def set_helpful(slug:str,data:HelpfulInput,request:Request,db=Depends(db_session)):
    valid(slug);user=current_user(request,db)
    identity_guard(request,"article-helpful",user.email,60,300)
    # Serialize simultaneous changes from the same account before checking the unique key.
    changed=db.execute(update(User).where(User.id==user.id,User.verified_at.is_not(None)).values(name=User.name))
    if changed.rowcount!=1:db.rollback();raise HTTPException(409,"Account changed. Sign in again.")
    if data.helpful:
        if db.get(ArticleHelpful,(slug,user.id)) is None:db.add(ArticleHelpful(slug=slug,user_id=user.id))
    else:
        db.execute(delete(ArticleHelpful).where(ArticleHelpful.slug==slug,ArticleHelpful.user_id==user.id))
    db.commit()
    return payload(db,slug,user)
