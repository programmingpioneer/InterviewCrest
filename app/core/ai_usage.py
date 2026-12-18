"""Shared conservative AI attempt reservations; caller owns transaction."""
from datetime import timedelta
from sqlalchemy import select
from app.db.models import User, UsageLedger, utcnow

def lock_usage_owner(db, user_id):
    return db.scalar(select(User.id).where(User.id==user_id).with_for_update()) is not None

def reserve_attempts(db, user_id, operation_key, daily_units):
    """Call after owner lock and atomic job claim; rollback on False.

    A reservation covers the gateway's maximum two adapter attempts.
    The ledger measures reserved units, not tokens or money.
    """
    start=utcnow().replace(hour=0,minute=0,second=0,microsecond=0)
    units=list(db.scalars(select(UsageLedger.units).where(
        UsageLedger.user_id==user_id,UsageLedger.created_at>=start,
        UsageLedger.created_at<start+timedelta(days=1)).with_for_update()))
    if sum(units)+2>daily_units:
        return False
    db.add(UsageLedger(user_id=user_id,operation_key=operation_key,units=2))
    return True
