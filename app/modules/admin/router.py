"""Admin API foundation; not mounted in production."""
from fastapi import APIRouter, Depends
from app.modules.auth.authorization import require_admin
from app.db.models import User

router=APIRouter(prefix="/admin")

@router.get("/access")
def admin_access(user: User=Depends(require_admin)):
    return {"authorized":True,"role":user.role}
