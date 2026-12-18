"""Bounded read-only publication retrieval. Never reads editorial pilot files."""
from sqlalchemy import select, and_
from app.db.models import Category,LearningTopic,LearningQuestion as Question,LearningQuestionRevision as Revision,LearningQuestionPublication as Publication,LearningQuestionSource as Source
from app.modules.learning.catalog import BY_SLUG
from app.modules.learning.planned_topics import find_topic
from app.modules.learning.question_bank import _validated

MAX_PAGE=10
DIFFICULTIES={"beginner","intermediate","advanced"}

def resolve_topic(db,category_slug,topic_slug):
    c=BY_SLUG.get(category_slug)
    path=find_topic(category_slug,topic_slug)
    if c is None or path is None:raise LookupError("Unknown learning topic")
    category=db.scalar(select(Category).where(Category.slug==c.slug))
    if category is None:return None
    if category.slug!=c.slug or category.name!=c.name:raise ValueError("Category mapping conflict")
    parent=None
    for node in path:
        row=db.scalar(select(LearningTopic).where(LearningTopic.category_id==category.id,LearningTopic.slug==node.slug))
        if row is None:return None
        if row.slug!=node.slug or row.title!=node.title or row.parent_id!=parent:
            raise ValueError("Topic mapping conflict")
        parent=row.id
    return parent

def list_published(db,category_slug,topic_slug,*,difficulty=None,after=0,limit=5):
    """Exact topic only; keyset pagination over current published IDs, not a frozen snapshot."""
    if type(limit) is not int or not 1<=limit<=MAX_PAGE:raise ValueError("Invalid page size")
    if type(after) is not int or not 0<=after<=2147483647:raise ValueError("Invalid cursor")
    if difficulty is not None and difficulty not in DIFFICULTIES:raise ValueError("Invalid difficulty")
    topic_id=resolve_topic(db,category_slug,topic_slug)
    if topic_id is None:return {"status":"unmapped","items":[],"next_after":None}
    # Select bounded revision keys, then join sources in the same statement.
    # Source positions are constrained to 1..5 and unique per revision.
    keys=(select(Question.id.label("qid"),Publication.version.label("ver"))
        .join(Publication,Publication.question_id==Question.id)
        .join(Revision,and_(Revision.question_id==Publication.question_id,Revision.version==Publication.version))
        .where(Question.topic_id==topic_id,Question.id>after,Revision.state=="published"))
    if difficulty is not None:keys=keys.where(Revision.difficulty==difficulty)
    keys=keys.order_by(Question.id).limit(limit+1).subquery()
    rows=db.execute(select(Question,Revision,Publication,Source)
        .select_from(keys)
        .join(Question,Question.id==keys.c.qid)
        .join(Revision,and_(Revision.question_id==keys.c.qid,Revision.version==keys.c.ver))
        .join(Publication,and_(Publication.question_id==keys.c.qid,Publication.version==keys.c.ver))
        .outerjoin(Source,and_(Source.question_id==keys.c.qid,Source.version==keys.c.ver))
        .order_by(Question.id,Source.position)).all()
    groups={}
    for q,r,p,s in rows:
        if q.id not in groups:groups[q.id]=(q,r,p,[])
        if s is not None:groups[q.id][3].append(s)
    items=[]
    for q,r,p,sources in list(groups.values())[:limit]:
        data=_validated(db,r,sources=sources)
        items.append({"id":q.id,"topic_id":q.topic_id,"slug":q.slug,"version":r.version,
            "reviewed_at":r.reviewed_at,"published_at":p.published_at,**data.model_dump()})
    return {"status":"available","items":items,"next_after":items[-1]["id"] if len(groups)>limit else None}
