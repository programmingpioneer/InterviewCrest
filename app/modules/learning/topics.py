"""Internal topic hierarchy service. No public write or publication endpoint."""
from typing import Annotated
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select,or_,and_
from app.db.models import Category,LearningTopic

MAX_DEPTH=4
MAX_PAGE=100

class TopicInput(BaseModel):
    model_config=ConfigDict(strict=True,extra="forbid",str_strip_whitespace=True)
    category_id: int=Field(gt=0)
    parent_id: int|None=Field(default=None,gt=0)
    slug: str=Field(min_length=1,max_length=100,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str=Field(min_length=1,max_length=150)
    sort_order: int=Field(default=0,ge=0,le=1000000)
    @field_validator("title")
    @classmethod
    def clean_title(cls,value):
        if any(ord(c)<32 or 127<=ord(c)<=159 for c in value):
            raise ValueError("Control characters not allowed")
        return value

def create_topic(db,raw):
    """Append-only identity creation; caller commits/rolls back. No reparent/delete."""
    data=TopicInput.model_validate(raw)
    category=db.scalar(select(Category.id).where(Category.id==data.category_id).with_for_update())
    if category is None:raise LookupError("Category not found")
    parent_id=data.parent_id
    seen=set()
    while parent_id is not None:
        if parent_id in seen or len(seen)>=MAX_DEPTH-1:
            raise ValueError("Invalid topic ancestry or depth limit")
        seen.add(parent_id)
        parent=db.scalar(select(LearningTopic).where(LearningTopic.id==parent_id,LearningTopic.category_id==data.category_id).with_for_update())
        if parent is None:raise LookupError("Parent topic not found in category")
        parent_id=parent.parent_id
    topic=LearningTopic(**data.model_dump())
    db.add(topic);db.flush()
    return topic

def list_children(db,category_id,parent_id=None,*,limit=50,after=None):
    """Bounded internal keyset page ordered by sort_order then stable id."""
    if type(category_id) is not int or category_id<=0 or (parent_id is not None and (type(parent_id) is not int or parent_id<=0)):
        raise ValueError("Invalid category or parent")
    if type(limit) is not int or not 1<=limit<=MAX_PAGE:
        raise ValueError("Invalid page size")
    if after is not None and (not isinstance(after,tuple) or len(after)!=2 or any(type(v) is not int for v in after) or not 0<=after[0]<=1000000 or after[1]<=0):
        raise ValueError("Invalid page cursor")
    if db.get(Category,category_id) is None:raise LookupError("Category not found")
    if parent_id is not None and db.scalar(select(LearningTopic.id).where(LearningTopic.category_id==category_id,LearningTopic.id==parent_id)) is None:
        raise LookupError("Parent topic not found in category")
    stmt=select(LearningTopic).where(LearningTopic.category_id==category_id,LearningTopic.parent_id==parent_id)
    if after is not None:
        order,ident=after
        stmt=stmt.where(or_(LearningTopic.sort_order>order,and_(LearningTopic.sort_order==order,LearningTopic.id>ident)))
    rows=list(db.scalars(stmt.order_by(LearningTopic.sort_order,LearningTopic.id).limit(limit+1)))
    page=rows[:limit]
    cursor=(page[-1].sort_order,page[-1].id) if len(rows)>limit else None
    return page,cursor
