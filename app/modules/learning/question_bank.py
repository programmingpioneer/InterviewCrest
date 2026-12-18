"""Internal reviewed question bank. No HTTP writes, source fetching or AI activation."""
from typing import Literal
from urllib.parse import urlsplit
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from sqlalchemy import select,func,update
from app.db.models import (User,LearningTopic,LearningQuestion,LearningQuestionRevision as Revision,
    LearningQuestionSource as Source,LearningQuestionPublication as Publication,AuditEvent,utcnow)

class StrictInput(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid",str_strip_whitespace=True)

class SourceInput(StrictInput):
    kind:Literal["official_technical","official_admission","public_employer","candidate_report","behavioral_framework","reviewed_scenario"]
    title:str=Field(min_length=1,max_length=250)
    url:str=Field(min_length=1,max_length=2048)
    attribution:str=Field(min_length=1,max_length=500)
    evidence_note:str=Field(min_length=1,max_length=2000)
    @field_validator("url")
    @classmethod
    def source_url(cls,value):
        if any(c.isspace() or ord(c)<32 for c in value) or "\\" in value:
            raise ValueError("Invalid source URL")
        u=urlsplit(value)
        if u.scheme!="https" or not u.hostname or u.username is not None or u.password is not None:
            raise ValueError("HTTPS source without credentials required")
        if u.port not in (None,443):raise ValueError("Invalid source port")
        return value

class RevisionInput(StrictInput):
    prompt:str=Field(min_length=5,max_length=1000)
    sample_answer:str=Field(min_length=1,max_length=4000)
    explanation:str=Field(min_length=1,max_length=4000)
    example:str=Field(min_length=1,max_length=4000)
    follow_up:str=Field(min_length=1,max_length=1000)
    common_mistake:str=Field(min_length=1,max_length=2000)
    difficulty:Literal["beginner","intermediate","advanced"]
    origin:Literal["original_practice","reported_experience","official_sample","ai_assisted_practice"]
    sources:list[SourceInput]=Field(min_length=1,max_length=5)
    @model_validator(mode="after")
    def provenance(self):
        if len({s.url for s in self.sources})!=len(self.sources):raise ValueError("Duplicate source")
        kinds={s.kind for s in self.sources}
        if self.origin=="reported_experience" and "candidate_report" not in kinds:
            raise ValueError("Reported experience needs a candidate report source")
        if self.origin=="official_sample" and not kinds.intersection({"official_technical","official_admission","public_employer"}):
            raise ValueError("Official sample needs an official source")
        return self

class IdentityInput(StrictInput):
    topic_id:int=Field(gt=0)
    slug:str=Field(min_length=1,max_length=100,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

class ReviewInput(StrictInput):
    approved:bool
    note:str=Field(min_length=1,max_length=2000)

def _staff(db,actor_id):
    if type(actor_id) is not int or actor_id<=0:raise PermissionError("Staff required")
    actor=db.scalar(select(User).where(User.id==actor_id,User.role=="admin",User.verified_at.is_not(None)).execution_options(populate_existing=True))
    if actor is None:raise PermissionError("Verified administrator required")

def _identity(db,question_id):
    if type(question_id) is not int or question_id<=0:raise ValueError("Invalid question")
    q=db.scalar(select(LearningQuestion).where(LearningQuestion.id==question_id).with_for_update().execution_options(populate_existing=True))
    if q is None:raise LookupError("Question not found")
    return q

def _revision(db,qid,version):
    if type(version) is not int or version<=0:raise ValueError("Invalid revision")
    r=db.scalar(select(Revision).where(Revision.question_id==qid,Revision.version==version).with_for_update().execution_options(populate_existing=True))
    if r is None:raise LookupError("Revision not found")
    return r

def _audit(db,actor,action,qid,version):
    db.add(AuditEvent(actor_id=actor,action="learning_question."+action,target=f"{qid}:{version}"))

def _change(db,r,expected,state,**values):
    changed=db.execute(update(Revision).where(Revision.question_id==r.question_id,Revision.version==r.version,Revision.state==expected).values(state=state,**values))
    if changed.rowcount!=1:raise ValueError("Revision state changed")

def _latest(db,qid):
    return db.scalar(select(Revision.version).where(Revision.question_id==qid).order_by(Revision.version.desc()).limit(1).with_for_update()) or 0

def create_question(db,actor_id,raw):
    _staff(db,actor_id)
    data=IdentityInput.model_validate(raw)
    if db.get(LearningTopic,data.topic_id) is None:raise LookupError("Topic not found")
    q=LearningQuestion(**data.model_dump());db.add(q);db.flush()
    _audit(db,actor_id,"created",q.id,0)
    return q

def create_revision(db,actor_id,question_id,raw):
    _staff(db,actor_id)
    data=RevisionInput.model_validate(raw)
    q=_identity(db,question_id)
    version=_latest(db,q.id)+1
    r=Revision(question_id=q.id,version=version,author_id=actor_id,state="draft",**data.model_dump(exclude={"sources"}))
    db.add(r);db.flush()
    db.add_all([Source(question_id=q.id,version=version,position=i,**s.model_dump()) for i,s in enumerate(data.sources,1)])
    _audit(db,actor_id,"draft_created",q.id,version)
    db.flush()
    return r

def submit_review(db,actor_id,question_id,version):
    _staff(db,actor_id);_identity(db,question_id)
    r=_revision(db,question_id,version)
    if r.author_id!=actor_id or r.state!="draft":raise ValueError("Only the draft author may submit")
    _change(db,r,"draft","review");_audit(db,actor_id,"submitted",question_id,version)

def review_revision(db,actor_id,question_id,version,raw):
    _staff(db,actor_id);data=ReviewInput.model_validate(raw);_identity(db,question_id)
    r=_revision(db,question_id,version)
    if r.state!="review" or actor_id==r.author_id:raise ValueError("Independent review required")
    _change(db,r,"review","approved" if data.approved else "rejected",reviewer_id=actor_id,review_note=data.note,reviewed_at=utcnow())
    _audit(db,actor_id,"approved" if data.approved else "rejected",question_id,version)

def _sources(db,r):
    return list(db.scalars(select(Source).where(Source.question_id==r.question_id,Source.version==r.version).order_by(Source.position).limit(6)))

def _validated(db,r,*,sources=None):
    if sources is None:sources=_sources(db,r)
    data=RevisionInput.model_validate({**{name:getattr(r,name) for name in RevisionInput.model_fields if name!="sources"},"sources":[{name:getattr(s,name) for name in SourceInput.model_fields} for s in sources]})
    if r.reviewer_id is None or r.reviewer_id==r.author_id or r.reviewed_at is None or not r.review_note or not r.review_note.strip():
        raise ValueError("Independent review metadata missing")
    return data

def publish_revision(db,actor_id,question_id,version):
    _staff(db,actor_id);_identity(db,question_id)
    r=_revision(db,question_id,version)
    if r.state!="approved" or version!=_latest(db,question_id):raise ValueError("Only latest approved revision may publish")
    _validated(db,r)
    prior=db.scalar(select(Publication).where(Publication.question_id==question_id).with_for_update().execution_options(populate_existing=True))
    if prior is not None:
        old=_revision(db,question_id,prior.version)
        if old.version>=version or old.state!="published":raise ValueError("Invalid publication pointer")
        _change(db,old,"published","superseded")
        prior.version=version;prior.published_at=utcnow()
    else:db.add(Publication(question_id=question_id,version=version))
    _change(db,r,"approved","published")
    _audit(db,actor_id,"published",question_id,version);db.flush()

def withdraw_question(db,actor_id,question_id,version):
    _staff(db,actor_id);_identity(db,question_id)
    pointer=db.scalar(select(Publication).where(Publication.question_id==question_id).with_for_update().execution_options(populate_existing=True))
    if pointer is None or pointer.version!=version:raise ValueError("Publication changed")
    r=_revision(db,question_id,version)
    _change(db,r,"published","withdrawn");db.delete(pointer)
    _audit(db,actor_id,"withdrawn",question_id,version);db.flush()

def published_question(db,question_id):
    """Public/AI-safe candidate DTO; no drafts, staff identifiers or internal notes."""
    row=db.execute(select(LearningQuestion,Revision,Publication).join(Publication,Publication.question_id==LearningQuestion.id).join(Revision,(Revision.question_id==Publication.question_id)&(Revision.version==Publication.version)).where(LearningQuestion.id==question_id,Revision.state=="published")).one_or_none()
    if row is None:return None
    q,r,p=row
    data=_validated(db,r)
    return {"id":q.id,"topic_id":q.topic_id,"slug":q.slug,"version":r.version,"reviewed_at":r.reviewed_at,"published_at":p.published_at,**data.model_dump()}
