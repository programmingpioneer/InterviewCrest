"""Same-origin local support request intake. No email transmission, no read API."""
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db.models import SupportRequest
from app.modules.auth.router import db_session, identity_guard

class SupportRoute(APIRoute):
    def get_route_handler(self):
        handler=super().get_route_handler()
        async def checked(request):
            try:return await handler(request)
            except RequestValidationError:
                return JSONResponse({"detail":"Check your name, email, topic and message."},status_code=422,headers={"Cache-Control":"no-store"})
        return checked

router=APIRouter(prefix="/support",route_class=SupportRoute)
class TicketInput(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    request_key:str=Field(pattern=r"^[0-9a-f]{32}$",strict=True)
    name:str=Field(min_length=1,max_length=120,strict=True)
    email:EmailStr=Field(max_length=254)
    topic:Literal["account","privacy","device","scoring","other"]
    message:str=Field(min_length=10,max_length=2000,strict=True)

def receipt(row,data):
    if (row.name,row.email,row.topic,row.message)!=(data.name,str(data.email),data.topic,data.message):
        raise HTTPException(409,"Request changed. Please submit it again.")
    return {"ticket_id":"IC-"+row.id.upper(),"status":"saved"}

@router.post("/tickets",status_code=201)
def save_ticket(data:TicketInput,request:Request,db=Depends(db_session)):
    peer=request.client.host if request.client else "unknown"
    # Bound anonymous submissions by both peer and email; same-origin middleware
    # rejects cross-site writes, and the body middleware enforces a byte limit.
    existing=db.scalar(select(SupportRequest).where(SupportRequest.request_key==data.request_key))
    if existing:return receipt(existing,data)
    identity_guard(request,"support-peer",peer,10,900)
    identity_guard(request,"support-email",str(data.email),5,900)
    row=SupportRequest(id=uuid4().hex,request_key=data.request_key,name=data.name,email=str(data.email),topic=data.topic,message=data.message)
    db.add(row)
    try:db.commit()
    except IntegrityError:
        db.rollback()
        existing=db.scalar(select(SupportRequest).where(SupportRequest.request_key==data.request_key))
        if existing:return receipt(existing,data)
        raise HTTPException(503,"Unable to save the request. Try again.")
    return receipt(row,data)
