"""Authenticated local learning state API; identity is always from the session."""
from typing import Annotated
from fastapi import APIRouter,Depends,HTTPException,Query,Path,Request
from pydantic import Field
from sqlalchemy.exc import IntegrityError,SQLAlchemyError
from app.modules.auth.authorization import current_user
from app.modules.auth.router import db_session
from app.modules.learning.question_bank import StrictInput
from app.modules.learning.planned_topics import find_topic
from app.modules.learning import personal_state as state
from app.core.rate_limit import LocalRateLimiter

router=APIRouter(prefix="/learning-state")
ID=Annotated[int,Path(gt=0,le=2147483647)]
class Change(StrictInput):
    enabled:bool
    version:int=Field(gt=0,le=2147483647)

def run(db,action,*,write=False):
    try:
        result=action()
        if write:db.commit()
        return result
    except state.PublicationChanged:
        db.rollback();raise HTTPException(409,"Question or study revision changed") from None
    except LookupError:
        db.rollback();raise HTTPException(404,"Question unavailable") from None
    except PermissionError:
        db.rollback();raise HTTPException(403,"Verified owner required") from None
    except IntegrityError:
        db.rollback();raise HTTPException(409,"Learning state conflict; refresh and retry") from None
    except (SQLAlchemyError,ValueError):
        db.rollback();raise HTTPException(503,"Learning state unavailable") from None

def limit_write(request,user):
    if not request.app.state.learning_state_limiter.allow(("learning-state",user.id),60,60):
        raise HTTPException(429,"Too many learning updates",headers={"Retry-After":"60"})

@router.get("/questions")
def states(ids:Annotated[list[Annotated[int,Query(gt=0,le=2147483647)]],Query(min_length=1,max_length=10)],user=Depends(current_user),db=Depends(db_session)):
    return run(db,lambda:{"items":state.question_states(db,user.id,list(dict.fromkeys(ids)))})

@router.put("/questions/{qid}/saved")
def save(qid:ID,data:Change,request:Request,user=Depends(current_user),db=Depends(db_session)):
    limit_write(request,user)
    def action():
        state.set_saved(db,user.id,qid,data.enabled,data.version)
        return {"id":qid,"saved":data.enabled}
    return run(db,action,write=True)

@router.put("/questions/{qid}/studied")
def study(qid:ID,data:Change,request:Request,user=Depends(current_user),db=Depends(db_session)):
    limit_write(request,user)
    def action():
        state.set_studied(db,user.id,qid,data.enabled,data.version)
        return {"id":qid,"studied_version":data.version if data.enabled else None}
    return run(db,action,write=True)

@router.get("/saved")
def saved(after:int=Query(0,ge=0,le=2147483647),limit:int=Query(5,ge=1,le=10),user=Depends(current_user),db=Depends(db_session)):
    return run(db,lambda:state.saved_page(db,user.id,after,limit))

@router.get("/progress")
def overview(user=Depends(current_user),db=Depends(db_session)):
    return run(db,lambda:state.progress_overview(db,user.id))

@router.get("/progress/{category}/{topic}")
def progress(category:str,topic:str,user=Depends(current_user),db=Depends(db_session)):
    if not find_topic(category,topic):raise HTTPException(404,"Unknown learning topic")
    return run(db,lambda:state.topic_progress(db,user.id,category,topic))

class GuideChange(StrictInput):
    enabled: bool


@router.put("/guides/{category}/{topic}")
def bookmark(category: str, topic: str, data: GuideChange, request: Request,
             user=Depends(current_user), db=Depends(db_session)):
    from app.db.models import SavedGuide
    from .lessons import LESSONS

    key = f"{category}/{topic}"
    if key not in LESSONS:
        raise HTTPException(404, "Guide unavailable")
    limit_write(request, user)

    def action():
        state.lock_owner(db, user.id)
        item = db.get(SavedGuide, (user.id, key))
        if data.enabled and item is None:
            db.add(SavedGuide(user_id=user.id, topic=key))
        elif not data.enabled and item is not None:
            db.delete(item)
        return {"topic": key, "saved": data.enabled}

    return run(db, action, write=True)
