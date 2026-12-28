"""Staging transactional mail primitives. No send on import or issuance.

The caller commits an account challenge and outbox job together. A worker
regenerates the code/token with a stable secret and random job nonce, verifies
its digest, and uses a durable provider idempotency identifier. Existing local
TestMailer routes are deliberately not switched to this until staging wiring.
"""
from dataclasses import dataclass,field
from datetime import datetime,timedelta
from uuid import uuid4
import base64
import hashlib
import hmac
from sqlalchemy import and_,exists,or_,select,update
from app.db.models import MailOutboxJob,OTPChallenge,User,utcnow
from app.modules.auth.otp import digest_code,MAX_ATTEMPTS
from app.modules.auth.security import token_digest
from app.integrations.staging_mail import MailDeliveryError

MAX_SEND_ATTEMPTS=3
LEASE_SECONDS=45
PURPOSES={"verify":"verification","password_reset":"password_reset","account_deletion":"account_deletion"}


def _value(secret,job_id,challenge_id,purpose):
    if not isinstance(secret,bytes) or len(secret)<32:
        raise ValueError("Persistent secret required")
    mac=hmac.new(secret,f"interviewcrest:mail:v1:{purpose}:{job_id}:{challenge_id}".encode(),hashlib.sha256).digest()
    if purpose=="password_reset":
        return base64.urlsafe_b64encode(mac).decode().rstrip("=")
    return f"{int.from_bytes(mac,'big')%1_000_000:06d}"


def _digest(secret,challenge,value):
    if challenge.purpose=="password_reset":
        return token_digest(value)
    return digest_code(secret,challenge.id,value)


def issue_mail_challenge(db,user_id,purpose,secret,*,now=None):
    """Atomic issue; caller must commit and apply throttling first."""
    if purpose not in PURPOSES or not isinstance(secret,bytes) or len(secret)<32:
        raise ValueError("Invalid mail challenge configuration")
    now=now or utcnow()
    # Same user-first write lock as existing auth routes.
    eligibility=User.verified_at.is_(None) if purpose=="verify" else User.verified_at.is_not(None)
    if db.execute(update(User).where(User.id==user_id,User.role=="candidate",eligibility)
                  .values(password_hash=User.password_hash)).rowcount!=1:
        raise ValueError("Ineligible account")
    db.execute(update(OTPChallenge).where(OTPChallenge.user_id==user_id,
        OTPChallenge.purpose==purpose,OTPChallenge.consumed_at.is_(None)).values(consumed_at=now))
    job_id=uuid4().hex
    challenge=OTPChallenge(user_id=user_id,purpose=purpose,digest="pending",
        expires_at=now+timedelta(minutes=15 if purpose=="password_reset" else 10))
    db.add(challenge);db.flush()
    value=_value(secret,job_id,challenge.id,purpose)
    challenge.digest=_digest(secret,challenge,value)
    db.add(MailOutboxJob(id=job_id,challenge_id=challenge.id,status="pending",
        attempts=0,created_at=now,next_attempt_at=now))
    db.flush()
    return challenge.id


@dataclass(frozen=True)
class MailWork:
    job_id:str
    challenge_id:int
    lease_token:str=field(repr=False)
    recipient:str=field(repr=False)
    purpose:str
    value:str=field(repr=False)
    expires_at:datetime=field(repr=False)


def _available(now):
    return and_(MailOutboxJob.attempts<MAX_SEND_ATTEMPTS,MailOutboxJob.next_attempt_at<=now,
        or_(MailOutboxJob.status=="pending",and_(MailOutboxJob.status=="leased",MailOutboxJob.lease_until<=now)))


def _eligible(now):
    return exists(select(OTPChallenge.id).where(OTPChallenge.id==MailOutboxJob.challenge_id,
        OTPChallenge.purpose.in_(tuple(PURPOSES)),OTPChallenge.consumed_at.is_(None),
        OTPChallenge.attempts<MAX_ATTEMPTS,OTPChallenge.expires_at>now))


def claim_mail(factory,secret,*,now=None):
    """Claim one ready job; no database connection held by the caller/provider."""
    now=now or utcnow()
    with factory.begin() as db:
        # Bound candidate reads. CAS update prevents concurrent workers claiming
        # the same row even if their initial snapshots overlap.
        ids=list(db.scalars(select(MailOutboxJob.id).where(_available(now),_eligible(now))
            .order_by(MailOutboxJob.next_attempt_at,MailOutboxJob.id).limit(10)))
        for job_id in ids:
            token=uuid4().hex
            changed=db.execute(update(MailOutboxJob).where(MailOutboxJob.id==job_id,
                _available(now),_eligible(now)).values(status="leased",lease_token=token,
                    lease_until=now+timedelta(seconds=LEASE_SECONDS),attempts=MailOutboxJob.attempts+1))
            if changed.rowcount!=1:continue
            job=db.get(MailOutboxJob,job_id)
            challenge=db.get(OTPChallenge,job.challenge_id)
            user=db.get(User,challenge.user_id)
            if (user is None or user.role!="candidate" or
                (challenge.purpose=="verify")!=(user.verified_at is None)):
                job.status="cancelled";job.lease_token=None;job.lease_until=None
                continue
            value=_value(secret,job.id,challenge.id,challenge.purpose)
            if not hmac.compare_digest(_digest(secret,challenge,value),challenge.digest):
                job.status="failed";job.lease_token=None;job.lease_until=None
                continue
            return MailWork(job.id,challenge.id,token,user.email,PURPOSES[challenge.purpose],value,challenge.expires_at)
    return None


def finish_mail(factory,work,*,accepted_id=None,retryable=False,now=None):
    now=now or utcnow()
    with factory.begin() as db:
        job=db.get(MailOutboxJob,work.job_id)
        if job is None:return False
        receipt=None
        if accepted_id is not None:
            status="sent"
            receipt=hashlib.sha256(accepted_id.encode()).hexdigest()
            due=now
        else:
            due=now+timedelta(seconds=10 if job.attempts==1 else 30)
            status="pending" if retryable and job.attempts<MAX_SEND_ATTEMPTS and due<work.expires_at else "failed"
        changed=db.execute(update(MailOutboxJob).where(MailOutboxJob.id==work.job_id,
            MailOutboxJob.status=="leased",MailOutboxJob.lease_token==work.lease_token,
            MailOutboxJob.lease_until>now).values(status=status,next_attempt_at=due,
                lease_token=None,lease_until=None,provider_receipt_hash=receipt))
        return changed.rowcount==1


def process_one(factory,secret,mailer,*,now=None):
    work=claim_mail(factory,secret,now=now)
    if work is None:return False
    try:
        accepted_id=mailer.send(work.purpose,work.recipient,work.value,work.job_id)
    except MailDeliveryError as exc:
        finish_mail(factory,work,retryable=exc.retryable,now=now)
    except Exception:
        finish_mail(factory,work,retryable=False,now=now)
    else:
        finish_mail(factory,work,accepted_id=accepted_id,now=now)
    return True


def reap_mail_jobs(factory,*,now=None,batch_size=100):
    """Mark unusable jobs terminal in bounded batches; retain audit metadata."""
    if type(batch_size) is not int or not 1<=batch_size<=1000:
        raise ValueError("Invalid mail cleanup batch size")
    now=now or utcnow()
    active=MailOutboxJob.status.in_(("pending","leased"))
    invalid=~_eligible(now)
    exhausted=and_(MailOutboxJob.status=="leased",MailOutboxJob.lease_until<=now,
                  MailOutboxJob.attempts>=MAX_SEND_ATTEMPTS)
    with factory.begin() as db:
        ids=list(db.scalars(select(MailOutboxJob.id).where(active,or_(invalid,exhausted))
            .order_by(MailOutboxJob.created_at,MailOutboxJob.id).limit(batch_size)))
        if not ids:return 0
        cancelled=db.execute(update(MailOutboxJob).where(MailOutboxJob.id.in_(ids),active,invalid)
            .values(status="cancelled",lease_token=None,lease_until=None)).rowcount
        failed=db.execute(update(MailOutboxJob).where(MailOutboxJob.id.in_(ids),exhausted)
            .values(status="failed",lease_token=None,lease_until=None)).rowcount
        return cancelled+failed
