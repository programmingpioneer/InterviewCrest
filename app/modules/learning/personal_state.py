"""Owner-specific bookmarks and revision-aware self-reported study status."""
from sqlalchemy import select,func,and_
from app.db.models import (User,LearningQuestion as Question,LearningTopic as Topic,Category,
 LearningQuestionPublication as Publication,LearningQuestionRevision as Revision,
 SavedLearningQuestion as Saved,StudiedLearningQuestion as Studied,utcnow)
from app.modules.learning.question_bank import published_question
from app.modules.learning.retrieval import resolve_topic

class PublicationChanged(ValueError):
    pass

def lock_owner(db,user_id):
    if db.scalar(select(User.id).where(User.id==user_id,User.verified_at.is_not(None)).with_for_update()) is None:
        raise PermissionError("Verified owner required")

def current(db,qid,version=None):
    # Serialize changes against the same question identity as publication writers.
    if db.scalar(select(Question.id).where(Question.id==qid).with_for_update()) is None:
        raise LookupError("Question unavailable")
    pointer=db.scalar(select(Publication).where(Publication.question_id==qid).with_for_update().execution_options(populate_existing=True))
    if pointer is None:raise LookupError("Question unavailable")
    if version is not None and pointer.version!=version:raise PublicationChanged("Publication changed")
    item=published_question(db,qid)
    if item is None or item["version"]!=pointer.version:raise PublicationChanged("Publication changed")
    topic=db.get(Topic,item["topic_id"])
    category=db.get(Category,topic.category_id)
    if resolve_topic(db,category.slug,topic.slug)!=topic.id:raise LookupError("Question unavailable")
    return item

def set_saved(db,owner,qid,saved,version):
    lock_owner(db,owner)
    if saved:current(db,qid,version)
    row=db.scalar(select(Saved).where(Saved.user_id==owner,Saved.question_id==qid).with_for_update())
    if saved and row is None:db.add(Saved(user_id=owner,question_id=qid))
    if not saved and row is not None:db.delete(row)
    db.flush()

def set_studied(db,owner,qid,studied,version):
    lock_owner(db,owner)
    if studied:current(db,qid,version)
    row=db.scalar(select(Studied).where(Studied.user_id==owner,Studied.question_id==qid).with_for_update())
    if studied:
        if row is None:db.add(Studied(user_id=owner,question_id=qid,version=version))
        elif row.version!=version:row.version=version;row.studied_at=utcnow()
    elif row is not None:
        # Unmark only the revision the candidate saw, not a newer study record.
        if row.version!=version:raise PublicationChanged("Study record changed")
        db.delete(row)
    db.flush()

def question_states(db,owner,ids):
    saved=set(db.scalars(select(Saved.question_id).where(Saved.user_id==owner,Saved.question_id.in_(ids))))
    studied=dict(db.execute(select(Studied.question_id,Studied.version).where(Studied.user_id==owner,Studied.question_id.in_(ids))).all())
    return [{"id":qid,"saved":qid in saved,"studied_version":studied.get(qid)} for qid in ids]

def saved_page(db,owner,after,limit):
    rows=list(db.scalars(select(Saved).where(Saved.user_id==owner,Saved.question_id>after).order_by(Saved.question_id).limit(limit+1)))
    items=[]
    for row in rows[:limit]:
        item=published_question(db,row.question_id)
        result={"id":row.question_id,"saved_at":row.saved_at,"available":False}
        if item is not None:
            topic=db.get(Topic,item["topic_id"])
            category=db.get(Category,topic.category_id)
            try:
                mapped=resolve_topic(db,category.slug,topic.slug)==topic.id
            except LookupError:
                mapped=False
            if mapped:
                result.update(available=True,category=category.slug,topic=topic.slug,prompt=item["prompt"],difficulty=item["difficulty"],version=item["version"])
        items.append(result)
    return {"items":items,"next_after":items[-1]["id"] if len(rows)>limit else None}

def topic_progress(db,owner,category,topic):
    tid=resolve_topic(db,category,topic)
    if tid is None:return {"status":"unmapped","published":0,"studied":0}
    counts=db.execute(progress_query(owner).where(Question.topic_id==tid)).one()
    return {"status":"available","published":counts[0],"studied":counts[1]}

def progress_query(owner):
    return (select(func.count(Question.id),func.count(Studied.question_id))
      .select_from(Question).join(Publication,Publication.question_id==Question.id)
      .join(Revision,and_(Revision.question_id==Publication.question_id,Revision.version==Publication.version,Revision.state=="published"))
      .outerjoin(Studied,and_(Studied.user_id==owner,Studied.question_id==Question.id,Studied.version==Publication.version))
    )

def progress_overview(db, owner):
    from app.modules.learning.catalog import BY_SLUG
    from app.modules.learning.planned_topics import find_topic
    query = (progress_query(owner).add_columns(Topic.id, Category.slug, Topic.slug)
             .join(Topic, Topic.id == Question.topic_id)
             .join(Category, Category.id == Topic.category_id)
             .group_by(Topic.id, Category.slug, Topic.slug)
             .order_by(Category.slug, Topic.slug))
    items = []
    for published, studied, tid, category, topic in db.execute(query).all():
        path = find_topic(category, topic)
        if path and resolve_topic(db, category, topic) == tid:
            items.append(dict(category=category, topic=topic, category_name=BY_SLUG[category].name,
                              title=path[-1].title, published=published, studied=studied))
    return {"items": items}
