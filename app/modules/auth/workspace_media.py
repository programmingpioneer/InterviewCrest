"""Private versioned R2 storage. SQL transactions never span network I/O."""
from datetime import timedelta
from collections import OrderedDict
from threading import Lock
from time import monotonic
from hashlib import sha256
import hmac
from uuid import uuid4
from sqlalchemy import delete, select, update
from sqlalchemy.exc import SQLAlchemyError
from app.db.models import User, WorkspaceMediaObject as Object, utcnow
from app.integrations.staging_media import MediaError, MediaRef, MAX_BYTES

def _ref(row):
    return MediaRef(row.key,row.size,row.checksum)

class WorkspaceMedia:
    def __init__(self,factory,store,secret):
        self.factory=factory
        self.store=store
        self.secret=secret
        self._avatar_cache=OrderedDict()
        self._avatar_cache_lock=Lock()
    def _owner(self,user_id):
        return hmac.new(self.secret,("workspace-media:"+str(user_id)).encode(),sha256).hexdigest()[:32]
    def _lock_user(self,db,user_id):
        changed=db.execute(update(User).where(User.id==user_id,User.verified_at.is_not(None)).values(name=User.name))
        if changed.rowcount!=1:raise MediaError("Account changed. Sign in again.")
    def _active(self,db,user_id,kind):
        return select(Object).where(Object.user_id==user_id,Object.kind==kind,Object.state=="active")
    def kinds(self,db,user_id):
        return set(db.scalars(select(Object.kind).where(Object.user_id==user_id,Object.state=="active")).all())
    def upload(self,user_id,kind,data,*,only_if_absent=False):
        owner=self._owner(user_id)
        ref=MediaRef(f"profile/{owner}/{kind}/{uuid4().hex}.webp",len(data),sha256(data).hexdigest())
        # Reserve before network operations, so an ambiguous upload or crash
        # always leaves a durable cleanup record.
        try:
            with self.factory.begin() as db:
                self._lock_user(db,user_id)
                if only_if_absent and db.scalar(self._active(db,user_id,kind).with_for_update()) is not None:return False
                db.add(Object(key=ref.key,user_id=user_id,owner=owner,kind=kind,
                    size=ref.size,checksum=ref.checksum,state="pending",updated_at=utcnow()))
            self.store.put(owner,kind,data,ref=ref)
            with self.factory.begin() as db:
                self._lock_user(db,user_id)
                row=db.scalar(select(Object).where(Object.key==ref.key,Object.state=="pending").with_for_update())
                if row is None:raise MediaError("Media upload expired")
                now=utcnow()
                if only_if_absent and db.scalar(self._active(db,user_id,kind).with_for_update()) is not None:
                    row.state="retired";row.updated_at=now
                    return False
                db.execute(update(Object).where(Object.user_id==user_id,Object.kind==kind,
                    Object.state=="active").values(state="retired",updated_at=now))
                row.state="active";row.updated_at=now
            if kind=="avatar":self._evict_avatar(user_id)
        except (SQLAlchemyError,MediaError):
            # If the pointer transaction succeeded despite a connection error,
            # never delete an active object. Only pending records are retired.
            try:
                with self.factory.begin() as db:
                    db.execute(update(Object).where(Object.key==ref.key,Object.state=="pending")
                        .values(state="retired",updated_at=utcnow()))
            except SQLAlchemyError:
                pass  # pending record is recovered by the bounded sweeper
            raise MediaError("Media upload unavailable") from None
    def read(self,user_id,kind):
        with self.factory() as db:
            row=db.scalar(self._active(db,user_id,kind))
            if row is None:return None
            owner,ref=row.owner,_ref(row)
        # Session authentication remains in the route. Every read checks today's
        # active SQL pointer above; only immutable, integrity-verified avatar
        # bytes are cached in this service instance, never by session or name.
        # Bounded to 32 x 512 KiB, and entries expire after 120 seconds.
        if kind!="avatar":return self.store.get(owner,kind,ref)
        key=(user_id,owner,ref)
        now=monotonic()
        with self._avatar_cache_lock:
            for entry,(deadline,_) in list(self._avatar_cache.items()):
                if deadline<=now:self._avatar_cache.pop(entry,None)
            hit=self._avatar_cache.get(key)
            if hit is not None:
                self._avatar_cache.move_to_end(key)
                return hit[1]
        data=self.store.get(owner,kind,ref)
        if isinstance(data,bytes) and 1<=len(data)<=MAX_BYTES:
            with self._avatar_cache_lock:
                self._avatar_cache[key]=(monotonic()+120,data)
                self._avatar_cache.move_to_end(key)
                while len(self._avatar_cache)>32:self._avatar_cache.popitem(last=False)
        return data
    def _evict_avatar(self,user_id):
        with self._avatar_cache_lock:
            for key in list(self._avatar_cache):
                if key[0]==user_id:self._avatar_cache.pop(key,None)
    def remove(self,user_id,kind):
        with self.factory.begin() as db:
            self._lock_user(db,user_id)
            db.execute(update(Object).where(Object.user_id==user_id,Object.kind==kind,
                Object.state=="active").values(state="retired",updated_at=utcnow()))
        if kind=="avatar":self._evict_avatar(user_id)
    def cleanup(self,now=None):
        """Retire abandoned reservations; delete only expired, non-active versions.
        R2 delete is idempotent. Concurrent sweepers may repeat a delete safely.
        A grace period protects in-flight reads; no external work under SQL locks.
        """
        now=now or utcnow()
        with self.factory.begin() as db:
            db.execute(update(Object).where(Object.state=="pending",
                Object.updated_at<now-timedelta(minutes=15))
                .values(state="retired",updated_at=now))
            rows=db.scalars(select(Object).where(Object.state=="retired",
                Object.updated_at<now-timedelta(minutes=2)).order_by(Object.updated_at).limit(4)).all()
            items=[(r.owner,r.kind,_ref(r)) for r in rows]
        for owner,kind,ref in items:
            try:self.store.delete(owner,kind,ref)
            except MediaError:break
            with self.factory.begin() as db:
                db.execute(delete(Object).where(Object.key==ref.key,Object.state=="retired"))
        return len(items)
