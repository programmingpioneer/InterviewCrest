"""Server-side authentication and role dependencies."""
from fastapi import Depends, HTTPException, Request
from app.modules.auth.router import db_session
from app.modules.auth.service import resolve_session
from app.db.models import User

def current_user(request: Request, db=Depends(db_session)) -> User:
    user=resolve_session(db,request.cookies.get("ic_session",""))
    if user is None:
        raise HTTPException(status_code=401,detail="Authentication required")
    return user

def require_admin(user: User=Depends(current_user)) -> User:
    if user.role!="admin":
        raise HTTPException(status_code=403,detail="Administrator access required")
    return user
