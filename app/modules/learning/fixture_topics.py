"""Explicit disposable-fixture mapping only; never called by HTTP or startup."""
from sqlalchemy import select
from app.db.models import Category, LearningTopic
from app.modules.learning.catalog import BY_SLUG
from app.modules.learning.planned_topics import TOPICS, flatten
from app.modules.learning.topics import create_topic

def map_planned_fixture(db, category_id, category_slug):
    """Require exact category identity and preflight all existing rows. Caller owns transaction."""
    if type(category_id) is not int or category_id<=0 or category_slug not in BY_SLUG:
        raise ValueError("Invalid fixture category")
    expected=BY_SLUG[category_slug]
    category=db.scalar(select(Category).where(Category.id==category_id).with_for_update())
    if category is None or (category.slug,category.name)!=(expected.slug,expected.name):
        raise ValueError("Fixture category identity mismatch")
    plan=list(flatten(TOPICS[category_slug]))
    wanted={node.slug:(node,parent,order) for node,parent,order,_ in plan}
    existing=list(db.scalars(select(LearningTopic).where(LearningTopic.category_id==category_id).limit(201).with_for_update()))
    if len(existing)>len(wanted):raise ValueError("Unexpected existing topics")
    mapped={row.slug:row for row in existing}
    by_id={row.id:row.slug for row in existing}
    for row in existing:
        item=wanted.get(row.slug)
        if item is None:raise ValueError("Unexpected existing topic")
        node,parent,order=item
        actual_parent=by_id.get(row.parent_id) if row.parent_id is not None else None
        if (row.parent_id is not None and actual_parent is None) or (row.title,actual_parent,row.sort_order)!=(node.title,parent,order):
            raise ValueError("Existing topic conflicts with planned fixture")
    created=0
    for node,parent,order,_ in plan:
        if node.slug in mapped:continue
        row=create_topic(db,{"category_id":category_id,"parent_id":mapped[parent].id if parent else None,"slug":node.slug,"title":node.title,"sort_order":order})
        mapped[node.slug]=row;created+=1
    return created
