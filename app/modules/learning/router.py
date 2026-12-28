"""Read-only learning directory. Deliberately independent of unpublished DB content."""
from html import escape
from .lessons import LESSONS, directory_links, lesson
from pathlib import Path
from dataclasses import asdict
from fastapi import APIRouter, HTTPException, Request, Response, Query
from typing import Literal
from fastapi.responses import HTMLResponse, RedirectResponse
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

def hub_page(template, title, **values):
    active = 'aria-current="page" '
    return page("learning-hub.html", {
        "TITLE": title,
        "HUB_ACTIVE": active if template == "guide-directory.html" else "",
        "SAVED_ACTIVE": active if template == "saved-topics.html" else "",
        "CONTENT": (ROOT/template).read_text(encoding="utf-8"),
        **values,
    })


@router.get("/learning-hub",include_in_schema=False)
def directory():
    return RedirectResponse("/learning-introduction",status_code=308)


def bookmark_button(key, saved):
    label = "Saved" if saved else "Save topic"
    return (f'<button type="button" class="button secondary bookmark" data-key="{escape(key)}" '
            f'aria-pressed="{str(saved).lower()}" aria-label="Bookmark {escape(LESSONS[key]["title"])}">'
            '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor" stroke-width="2">'
            '<path d="M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-7-4z"/></svg>'
            f'<span>{label}</span></button>')


def guide_bookmark(key, saved):
    if saved is not None:
        return bookmark_button(key, saved)
    return (f'<a class="button secondary bookmark" href="/login?guide={escape(key)}" aria-label="Save topic">'
            f'{guide_icon("bookmark")}<span>Save topic</span></a>')


def guide_icon(name):
    return f'<svg aria-hidden="true" width="20" height="20"><use href="/v2-static/guide-icons.svg#{name}"/></svg>'


def saved_page(keys):
    cards = []
    options = {}
    for key in keys:
        if key not in LESSONS:
            continue
        slug = key.split("/")[0]
        category = escape(BY_SLUG[slug].name)
        options[slug] = f'<option value="{slug}">{category}</option>'
        guide = LESSONS[key]
        summary = escape(guide["concept"].split(". ", 1)[0])
        cards.append(f"""<article class="hub-card" data-group="{slug}">
          <div class="track-meta"><span>{category}</span>{bookmark_button(key, True)}</div>
          <h2>{escape(guide["title"])}</h2><p class="hub-description">{summary}.</p>
          <div class="ic-actions"><a class="button secondary" href="/v2-static/public-guides/{key}.html">Open guide</a>
          <a class="button" href="/topic-interview?topic={key}"><svg width="16" height="16" aria-hidden="true"><use href="/v2-static/guide-icons.svg#mic"/></svg>Practice</a></div>
        </article>""")
    return hub_page("saved-topics.html", "Saved Topics", CARDS="".join(cards),
                    OPTIONS="".join(options.values()), COUNT=str(len(cards)))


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

def category_page(c,path=(),saved=None):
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
    key=f"{c.slug}/{selected.slug}" if selected else ""
    guide=lesson(key)
    guides=directory_links(c.slug) if not selected else ""
    if guides:
        reader=(f'<section class="curriculum"><div class="auth-card curriculum-search">'
                '<label class="sr-only" for="topic-search">Search this category’s guides</label>'
                '<input id="topic-search" type="search" placeholder="Search topics…" maxlength="100"></div><h2>Curriculum topics</h2>'
                f'{guides}<p id="topic-search-empty" role="status" hidden>No matching guides.</p></section>')
    rail = ""
    toolbar = '<header class="ic-bar"><strong>Learning Hub</strong><a class="button" href="/learning-hub">All categories</a></header>'
    mobile_title = ""
    mobile_bookmark = ""
    guide_action = ""
    if guide:
        bookmark = guide_bookmark(key, saved)
        practice_url = f"/topic-interview?topic={escape(key)}"
        mic = guide_icon("mic")
        trail = '<span aria-hidden="true">/</span>'.join(crumbs)
        toolbar = f'''<header class="study-bar">
        <nav aria-label="Breadcrumb">{trail}</nav>
        <div class="study-bar-actions">{bookmark}
        <a class="button study-action" href="{practice_url}">{mic} Practice topic</a></div></header>'''
        mobile_title = (f'<a class="study-back" href="/learning-hub/{escape(c.slug)}" '
                        f'aria-label="Back to {escape(c.name)} topics">{guide_icon("arrow-left")}</a>'
                        '<span>Study Guide</span>')
        mobile_bookmark = bookmark
        guide_action = f'''<div class="study-title-actions">
        <a class="button secondary study-action" href="#sample-questions">{guide_icon("book-open")} Self-review</a>
        <a class="button study-action" href="{practice_url}" aria-label="Start topic interview">{mic} Practice</a></div>'''
        if key == "software-engineering/encapsulation":
            check = """<p>Which practice breaks encapsulation even when a field is private?</p>
            <div class="check-options">
              <details><summary>A. Validating inputs in a constructor</summary><p>Validation helps the object start in a valid state.</p></details>
              <details><summary>B. Returning a mutable internal list</summary><p>Correct. A caller can change the list without going through the object’s rules.</p></details>
              <details><summary>C. Returning a number through a getter</summary><p>Reading a number does not give callers access to change the field.</p></details>
            </div>"""
        else:
            check = (f'<p>{escape(LESSONS[key]["prompt"])}</p>'
                     '<a class="study-link" href="#sample-questions">Review the answer outlines</a>')
        category_keys = [item for item in LESSONS if item.startswith(c.slug + "/")]
        position = category_keys.index(key)
        neighbors = "".join(
            f'<a href="/learning-hub/{neighbor}"><small>{label}</small><strong>{escape(LESSONS[neighbor]["title"])}</strong></a>'
            for label, index in (("Previous", position - 1), ("Next", position + 1))
            if 0 <= index < len(category_keys)
            for neighbor in (category_keys[index],)
        )
        rail=f'''<aside class="guide-rail" aria-label="Guide navigation and practice">
        <nav class="auth-card guide-contents" aria-label="Study guide sections"><h2>On this page</h2>
        <a href="#core-concept">1. Core concept</a><a href="#worked-example">2. Worked example</a>
        <a href="#sample-questions">3. Sample interview answers</a><a href="#common-mistake">4. Common mistakes</a><a href="#quick-check">5. Quick self-check</a></nav>
        <section id="quick-check" class="auth-card study-self-check"><h2>Quick self-check</h2>
        {check}</section>
        <section class="auth-card guide-practice"><p class="eyebrow">Voice practice</p><h2>Ready to explain it aloud?</h2>
        <p>Practice three questions on {escape(title)}.</p>
        <a id="start-topic" class="button study-action" href="{practice_url}">{mic} Start topic interview</a></section>
        <nav class="study-neighbors" aria-label="Adjacent study guides">{neighbors}</nav></aside>'''
    return page("learning-category.html",{
        "STUDY_CLASS":" study-view" if guide else "",
        "STUDY_ANCHOR":' id="bookmark"' if guide else "",
        "TOOLBAR":toolbar,"MOBILE_TITLE":mobile_title,"MOBILE_BOOKMARK":mobile_bookmark,
        "GUIDE_ACTION":guide_action,"READER":guide+reader,"GUIDE_RAIL":rail,
        "WORKSPACE_MODE":"guide-view" if guide else "category-browse" if guides else "taxonomy-view",
        "CONTENT_STATUS":"Practice guide" if guide else "Practice guides available" if guides else "Planned learning content",
        "NAME":escape(c.name),"TITLE":escape(title),"DESCRIPTION":escape(c.description if not selected else
            "Protect object invariants by bundling state with behavior and choosing strict visibility modifiers." if key == "software-engineering/encapsulation" else
            LESSONS[key]["concept"].split(". ",1)[0]+"." if guide else "Browse related topics and available reviewed questions."),
        "GROUP":escape(GROUPS[c.group]),"BREADCRUMBS":'<span aria-hidden="true">/</span>'.join(crumbs),
        "CATEGORY_URL":f"/learning-hub/{escape(c.slug,quote=True)}","OVERVIEW_CURRENT":' aria-current="page"' if not selected else '',
        "TREE":topic_tree(c,nodes,path),"SCOPE":scope,
        "SCOPE_HEADING":"Planned subtopics" if selected else "Planned topic areas",
        "CONTENT_LABEL":"STUDY GUIDE" if guide else "CURRICULUM" if guides else "ROADMAP"})

@router.get("/api/v1/learning-hub/categories/{slug}/topics")
def planned_topics(slug:str):
    if slug not in BY_SLUG:raise HTTPException(404,"Learning category not found")
    return {"status":"planned_taxonomy","category":slug,"topics":[asdict(node) for node in TOPICS[slug]]}

@router.get("/learning-hub/{slug}",include_in_schema=False)
def category(slug:str):
    if slug not in BY_SLUG:raise HTTPException(404,"Learning category not found")
    destination=f"/v2-static/public-tracks/{slug}.html" if (ROOT.parent/"static"/"public-tracks"/(slug+".html")).is_file() else "/learning-introduction"
    return RedirectResponse(destination,status_code=308)

@router.get("/learning-hub/{slug}/{topic_slug}",include_in_schema=False)
def topic(request:Request,slug:str,topic_slug:str):
    if slug not in BY_SLUG or find_topic(slug,topic_slug) is None:
        raise HTTPException(404,"Learning topic not found")
    key=f"{slug}/{topic_slug}"
    track=f"/v2-static/public-tracks/{slug}.html" if (ROOT.parent/"static"/"public-tracks"/(slug+".html")).is_file() else "/learning-introduction"
    target=(f"/v2-static/public-guides/{key}.html" if key in LESSONS else track)
    return RedirectResponse(target,status_code=308)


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
