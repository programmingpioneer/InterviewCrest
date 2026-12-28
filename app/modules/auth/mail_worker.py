"""Durable welcome events and a bounded, explicitly invoked staging dispatcher."""
from dataclasses import dataclass,field
from datetime import datetime,timedelta
from uuid import uuid4
import hashlib
from sqlalchemy import and_,or_,select,update
from sqlalchemy.exc import IntegrityError
from app.db.models import WelcomeMailJob,User,utcnow
from app.integrations.staging_mail import MailDeliveryError
from app.modules.auth.mail_outbox import MAX_SEND_ATTEMPTS,LEASE_SECONDS,process_one,reap_mail_jobs

WELCOME_TTL=timedelta(days=1)


def queue_welcome(db,user_id,*,now=None):
    """Called only inside the transaction that verifies a candidate."""
    now=now or utcnow()
    if db.scalar(select(WelcomeMailJob.id).where(WelcomeMailJob.user_id==user_id)):
        return False
    # Verification holds the user lock; unique constraint is the final guard.
    user=db.get(User,user_id)
    if not user or user.role!="candidate" or user.verified_at is None:
        raise ValueError("Verified candidate required")
    try:
        with db.begin_nested():
            db.add(WelcomeMailJob(id=uuid4().hex,user_id=user_id,status="pending",
                attempts=0,created_at=now,next_attempt_at=now))
            db.flush()
    except IntegrityError:
        if db.scalar(select(WelcomeMailJob.id).where(WelcomeMailJob.user_id==user_id)):
            return False
        raise
    return True


@dataclass(frozen=True)
class WelcomeWork:
    job_id:str
    lease_token:str=field(repr=False)
    recipient:str=field(repr=False)
    expires_at:datetime=field(repr=False)
    name:str=field(default="",repr=False)


def _ready(now):
    return and_(WelcomeMailJob.created_at>now-WELCOME_TTL,
        WelcomeMailJob.attempts<MAX_SEND_ATTEMPTS,WelcomeMailJob.next_attempt_at<=now,
        or_(WelcomeMailJob.status=="pending",
        and_(WelcomeMailJob.status=="leased",WelcomeMailJob.lease_until<=now)))


def claim_welcome(factory,*,now=None):
    now=now or utcnow()
    with factory.begin() as db:
        ids=list(db.scalars(select(WelcomeMailJob.id).where(_ready(now))
            .order_by(WelcomeMailJob.next_attempt_at,WelcomeMailJob.id).limit(10)))
        for job_id in ids:
            lease=uuid4().hex
            if db.execute(update(WelcomeMailJob).where(WelcomeMailJob.id==job_id,_ready(now))
                .values(status="leased",lease_token=lease,lease_until=now+timedelta(seconds=LEASE_SECONDS),
                    attempts=WelcomeMailJob.attempts+1)).rowcount!=1:
                continue
            job=db.get(WelcomeMailJob,job_id)
            user=db.get(User,job.user_id)
            if not user or user.role!="candidate" or user.verified_at is None:
                job.status="cancelled";job.lease_token=None;job.lease_until=None
                continue
            name=user.name.strip()
            if len(name)>120 or any(ord(c)<32 or ord(c)==127 or c in "<>" for c in name):name=""
            return WelcomeWork(job.id,lease,user.email,job.created_at+WELCOME_TTL,name)
    return None


def finish_welcome(factory,work,*,accepted_id=None,retryable=False,now=None):
    now=now or utcnow()
    with factory.begin() as db:
        job=db.get(WelcomeMailJob,work.job_id)
        if not job:return False
        receipt=None
        if accepted_id is not None:
            status="sent";due=now;receipt=hashlib.sha256(accepted_id.encode()).hexdigest()
        else:
            due=now+timedelta(seconds=10 if job.attempts==1 else 30)
            status="pending" if retryable and job.attempts<MAX_SEND_ATTEMPTS and due<work.expires_at else "failed"
        return db.execute(update(WelcomeMailJob).where(WelcomeMailJob.id==work.job_id,
            WelcomeMailJob.status=="leased",WelcomeMailJob.lease_token==work.lease_token,
            WelcomeMailJob.lease_until>now).values(status=status,next_attempt_at=due,
                lease_token=None,lease_until=None,provider_receipt_hash=receipt)).rowcount==1


def drain_one(factory,secret,mailer,*,now=None):
    """Challenge mail wins over welcome mail; never hold DB during network I/O."""
    if process_one(factory,secret,mailer,now=now):return True
    work=claim_welcome(factory,now=now)
    if work is None:return False
    try:
        accepted=mailer.send("welcome",work.recipient,work.name,work.job_id)
    except MailDeliveryError as exc:
        finish_welcome(factory,work,retryable=exc.retryable,now=now)
    except Exception:
        finish_welcome(factory,work,retryable=False,now=now)
    else:finish_welcome(factory,work,accepted_id=accepted,now=now)
    return True


def reap_welcome(factory,*,now=None,batch_size=100):
    if type(batch_size) is not int or not 1<=batch_size<=1000:
        raise ValueError("Invalid welcome cleanup batch size")
    now=now or utcnow()
    terminal=or_(WelcomeMailJob.created_at<=now-WELCOME_TTL,
        and_(WelcomeMailJob.status=="leased",WelcomeMailJob.lease_until<=now,
            WelcomeMailJob.attempts>=MAX_SEND_ATTEMPTS))
    active=WelcomeMailJob.status.in_(("pending","leased"))
    with factory.begin() as db:
        ids=list(db.scalars(select(WelcomeMailJob.id).where(active,terminal)
            .order_by(WelcomeMailJob.created_at,WelcomeMailJob.id).limit(batch_size)))
        if not ids:return 0
        return db.execute(update(WelcomeMailJob).where(WelcomeMailJob.id.in_(ids),active,terminal)
            .values(status="failed",lease_token=None,lease_until=None)).rowcount
