"""One durable anonymous practice trial per first-party browser credential."""
import hashlib
import hmac
import os
import re
import secrets
import time

from sqlalchemy import select
from app.db.models import GuestInterview, RateLimitBucket, utcnow

COOKIE="ic_guest_trial"
TTL=365*86400


class GuestTrial:
    def __init__(self,secret):
        if not isinstance(secret,bytes) or len(secret)<32:
            raise ValueError("Invalid guest trial configuration")
        self._key=hmac.digest(secret,b"interviewcrest:guest-trial:v1","sha256")

    def _sign(self,nonce):
        return hmac.new(self._key,b"cookie:"+nonce.encode("ascii"),hashlib.sha256).hexdigest()

    def bucket_id(self,request):
        value=request.cookies.get(COOKIE,"")
        if value.count(".")!=1:return None
        nonce,signature=value.split(".")
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}",nonce) or not re.fullmatch(r"[0-9a-f]{64}",signature):
            return None
        if not hmac.compare_digest(signature,self._sign(nonce)):return None
        return hmac.new(self._key,b"bucket:"+nonce.encode("ascii"),hashlib.sha256).hexdigest()

    def ensure_cookie(self,request,response):
        if self.bucket_id(request):return
        nonce=secrets.token_urlsafe(32)
        response.set_cookie(COOKIE,f"{nonce}.{self._sign(nonce)}",max_age=TTL,
                            httponly=True,secure=True,samesite="strict",path="/")

    @staticmethod
    def used(db,bucket_id):
        return bool(bucket_id and db.get(RateLimitBucket,bucket_id) is not None)

    @staticmethod
    def has_practice(db,owner_digest):
        # Also prevent replacing just the trial cookie while the existing
        # guest ownership credential still points to a valid interview.
        return bool(owner_digest and db.scalar(select(GuestInterview.id).where(
            GuestInterview.owner_digest==owner_digest,GuestInterview.expires_at>utcnow()).limit(1)))

    @staticmethod
    def reserve(db,bucket_id):
        # Insert alongside the interview in the same database transaction.
        # The primary key prevents concurrent independent attempts from using
        # the same trial; failed interview creation rolls the marker back.
        db.add(RateLimitBucket(bucket_id=bucket_id,count=1,expires_at=int(time.time())+TTL))


def configure_guest_trial(secret):
    mode=os.getenv("IC_GUEST_TRIAL_LIMIT","0")
    if mode not in ("0","1"):raise ValueError("Invalid guest trial limit")
    return GuestTrial(secret) if mode=="1" else None
