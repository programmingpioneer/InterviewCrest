"""Database-backed fixed-window quotas for multiple staging workers.

Fail closed on unavailable storage. HMAC keys avoid persisting raw identifiers.
A future runtime must apply coarse shared request budgets before individual keys
and run bounded expiry cleanup periodically. Not enabled in the local preview.
"""
import hashlib
import hmac
import json
import time
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.db.models import RateLimitBucket


class SharedRateLimiter:
    def __init__(self, session_factory, secret, namespace, *, clock=time.time):
        if not isinstance(secret,bytes) or len(secret)<32:
            raise ValueError("Shared quota key requires at least 32 bytes")
        if not isinstance(namespace,str) or not 1<=len(namespace)<=64:
            raise ValueError("Invalid quota namespace")
        self._factory=session_factory
        self._secret=secret
        self._namespace=namespace
        self._clock=clock

    def allow(self,key,limit,window):
        if (type(limit) is not int or not 1<=limit<=2_147_483_647
                or type(window) is not int or not 1<=window<=31_536_000):
            raise ValueError("Invalid rate policy")
        now=int(self._clock())
        start=(now//window)*window
        end=start+window
        # The trusted policy limit is deliberately not in the identity. Changing
        # it within a window must not create a fresh quota.
        try:
            raw=json.dumps([self._namespace,key,window,start],separators=(",",":"),
                           ensure_ascii=False,allow_nan=False).encode("utf-8")
        except (TypeError,ValueError):
            raise ValueError("Invalid quota key") from None
        if len(raw)>2048:
            raise ValueError("Invalid quota key")
        bid=hmac.new(self._secret,b"interviewcrest:quota:v1:"+raw,hashlib.sha256).hexdigest()
        stmt=update(RateLimitBucket).where(RateLimitBucket.bucket_id==bid,
            RateLimitBucket.count<limit).values(count=RateLimitBucket.count+1)
        try:
            with self._factory.begin() as db:
                if db.execute(stmt).rowcount==1:
                    return True
                # An existing saturated bucket cannot be reset. If a different
                # worker races the insert, retry the atomic predicate after the
                # savepoint is rolled back.
                if db.get(RateLimitBucket,bid) is not None:
                    return False
                try:
                    with db.begin_nested():
                        db.add(RateLimitBucket(bucket_id=bid,count=1,expires_at=end))
                        db.flush()
                    return True
                except IntegrityError:
                    return db.execute(stmt).rowcount==1
        except SQLAlchemyError:
            return False

    def reserve_many(self, policies):
        """Atomically reserve weighted counters; all buckets or none."""
        class Denied(Exception):pass
        try:
            now=int(self._clock())
            prepared=[]
            for key,limit,window,amount in policies:
                if any(type(v) is not int for v in (limit,window,amount)) or not (
                        1<=amount<=limit<=2_147_483_647 and 1<=window<=31_536_000):
                    return False
                start=now//window*window
                raw=json.dumps([self._namespace,key,window,start],separators=(",",":"),
                    ensure_ascii=False,allow_nan=False).encode("utf-8")
                if len(raw)>2048:return False
                bid=hmac.new(self._secret,b"interviewcrest:quota:v1:"+raw,hashlib.sha256).hexdigest()
                prepared.append((bid,limit,amount,start+window))
            if not prepared or len({v[0] for v in prepared})!=len(prepared):return False
            with self._factory.begin() as db:
                for bid,limit,amount,end in sorted(prepared):
                    stmt=update(RateLimitBucket).where(RateLimitBucket.bucket_id==bid,
                        RateLimitBucket.count<=limit-amount).values(count=RateLimitBucket.count+amount)
                    if db.execute(stmt).rowcount==1:continue
                    if db.get(RateLimitBucket,bid) is not None:raise Denied()
                    try:
                        with db.begin_nested():
                            db.add(RateLimitBucket(bucket_id=bid,count=amount,expires_at=end))
                            db.flush()
                    except IntegrityError:
                        if db.execute(stmt).rowcount!=1:raise Denied()
            return True
        except Exception:
            return False

    def cleanup_expired(self, *, batch_size=100):
        if type(batch_size) is not int or not 1<=batch_size<=1000:
            raise ValueError("Invalid cleanup batch size")
        now=int(self._clock())
        with self._factory.begin() as db:
            keys=list(db.scalars(select(RateLimitBucket.bucket_id).where(
                RateLimitBucket.expires_at<=now).order_by(RateLimitBucket.expires_at,
                RateLimitBucket.bucket_id).limit(batch_size)))
            if not keys:return 0
            return db.execute(delete(RateLimitBucket).where(
                RateLimitBucket.bucket_id.in_(keys),RateLimitBucket.expires_at<=now)).rowcount
