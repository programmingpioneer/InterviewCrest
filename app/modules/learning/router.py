"""Read-only learning directory. Deliberately independent of unpublished DB content."""
from html import escape
from pathlib import Path
from dataclasses import asdict
from fastapi import APIRouter, HTTPException, Request, Response, Query
from typing import Literal
from fastapi.responses import HTMLResponse
from app.modules.learning.catalog import CATEGORIES, BY_SLUG, GROUPS
from app.modules.learning.planned_topics import TOPICS, find_topic

router=APIRouter()
ROOT=Path(__file__).resolve().parents[2]/"templates"
def page(name, replacements):
    source=(ROOT/name).read_text(encoding="utf-8")
    for key,value in replacements.items():
        source=source.replace("{{"+key+"}}",value)
    return HTMLResponse(source,headers={"Cache-Control":"no-store"})

@router.get("/api/v1/learning-hub/categories")
def planned_categories():
    return {"status":"planned_directory","categories":[asdict(c) for c in CATEGORIES]}

@router.get("/learning-hub",include_in_schema=False)
def directory():
    cards=[]
    for c in CATEGORIES:
        title=escape(c.name)
        scope="".join(f"<li>{escape(item)}</li>" for item in c.scope[:3])
        cards.append(f'<article class="hub-card" data-group="{escape(c.group,quote=True)}"><p class="hub-card-group">{escape(GROUPS[c.group])}</p><h2>{title}</h2><p class="hub-description">{escape(c.description)}</p><ul class="hub-scope" aria-label="Planned areas">{scope}</ul><div class="hub-card-footer"><span class="hub-status">Content planned</span><a class="hub-link" href="/learning-hub/{escape(c.slug,quote=True)}" aria-label="Explore {title}">Explore category <span aria-hidden="true">&rarr;</span></a></div></article>')
    return page("learning-hub.html",{"CARDS":"".join(cards),"COUNT":str(len(CATEGORIES))})

def topic_url(category_slug,topic_slug):
    return f"/learning-hub/{category_slug}/{topic_slug}"

def topic_link(c,node,selected):
    current=' aria-current="page"' if node.slug==selected else ''
    return f'<a class="topic-link" href="{escape(topic_url(c.slug,node.slug),quote=True)}"{current}>{escape(node.title)}</a>'

def topic_tree(c,nodes,path):
    parts=[]
    active={node.slug for node in path}
    selected=path[-1].slug if path else None
    for node in nodes:
        if node.children:
            opened=' open' if node.slug in active else ''
            parts.append(f'<li><details class="topic-branch"{opened}><summary>{escape(node.title)}</summary><ul><li>{topic_link(c,node,selected)}</li>{topic_tree(c,node.children,path)}</ul></details></li>')
        else:
            parts.append(f'<li>{topic_link(c,node,selected)}</li>')
    return "".join(parts)

def category_page(c,path=()):
    nodes=TOPICS[c.slug]
    selected=path[-1] if path else None
    title=selected.title if selected else c.name
    children=selected.children if selected else nodes
    scope="".join(f'<li>{topic_link(c,node,None)}<span class="hub-status">Planned</span></li>' for node in children)
    if not scope:
        scope='<li class="topic-empty">No subtopics planned yet.</li>'
    crumbs=[f'<a href="/learning-hub">Learning Hub</a>',f'<a href="/learning-hub/{escape(c.slug,quote=True)}">{escape(c.name)}</a>' if selected else f'<span aria-current="page">{escape(c.name)}</span>']
    for i,node in enumerate(path):
        crumbs.append(f'<span aria-current="page">{escape(node.title)}</span>' if i==len(path)-1 else topic_link(c,node,None))
    reader=""
    if selected:
        reader=(ROOT/"learning-reader.html").read_text(encoding="utf-8")
        reader=reader.replace("{{CATEGORY_SLUG}}",escape(c.slug,quote=True)).replace("{{TOPIC_SLUG}}",escape(selected.slug,quote=True))
    return page("learning-category.html",{
        "READER":reader,"CONTENT_STATUS":"Topic preparation" if selected else "Planned learning content",
        "NAME":escape(c.name),"TITLE":escape(title),"DESCRIPTION":escape(c.description if not selected else "Study available reviewed questions and explore the planned preparation roadmap."),
        "GROUP":escape(GROUPS[c.group]),"BREADCRUMBS":'<span aria-hidden="true">/</span>'.join(crumbs),
        "CATEGORY_URL":f"/learning-hub/{escape(c.slug,quote=True)}","OVERVIEW_CURRENT":' aria-current="page"' if not selected else '',
        "TREE":topic_tree(c,nodes,path),"SCOPE":scope,
        "SCOPE_HEADING":"Planned subtopics" if selected else "Planned topic areas",
        "CONTENT_LABEL":"TOPIC ROADMAP" if selected else "PREPARATION ROADMAP"})

@router.get("/api/v1/learning-hub/categories/{slug}/topics")
def planned_topics(slug:str):
    if slug not in BY_SLUG:raise HTTPException(404,"Learning category not found")
    return {"status":"planned_taxonomy","category":slug,"topics":[asdict(node) for node in TOPICS[slug]]}

@router.get("/learning-hub/{slug}",include_in_schema=False)
def category(slug:str):
    c=BY_SLUG.get(slug)
    if c is None:raise HTTPException(404,"Learning category not found")
    return category_page(c)

@router.get("/learning-hub/{slug}/{topic_slug}",include_in_schema=False)
def topic(slug:str,topic_slug:str):
    c=BY_SLUG.get(slug)
    path=find_topic(slug,topic_slug)
    if c is None or path is None:raise HTTPException(404,"Learning topic not found")
    return category_page(c,path)

@router.get("/api/v1/learning-hub/categories/{slug}/topics/{topic_slug}/questions")
def published_questions(request:Request,slug:str,topic_slug:str,
    response:Response,difficulty:Literal["beginner","intermediate","advanced"]|None=None,
    after:int=Query(0,ge=0,le=2147483647),limit:int=Query(5,ge=1,le=10)):
    # Preview-only app does not have a DB. Never substitute pilot drafts or fake results.
    if not find_topic(slug,topic_slug):raise HTTPException(404,"Learning topic not found",headers={"Cache-Control":"no-store"})
    factory=getattr(request.app.state,"session_factory",None)
    if factory is None:raise HTTPException(503,"Question bank not connected",headers={"Cache-Control":"no-store"})
    from app.modules.learning.retrieval import list_published
    from sqlalchemy.exc import SQLAlchemyError
    try:
        with factory() as db:
            result=list_published(db,slug,topic_slug,difficulty=difficulty,after=after,limit=limit)
    except (SQLAlchemyError,ValueError):
        raise HTTPException(503,"Reviewed content unavailable",headers={"Cache-Control":"no-store"}) from None
    response.headers["Cache-Control"]="no-store"
    return {"category":slug,"topic":topic_slug,**result}
