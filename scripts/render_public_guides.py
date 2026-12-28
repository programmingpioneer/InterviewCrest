
"""Generate public Study Guide pages without candidate navigation or account state."""
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import quote
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.modules.learning.lessons import LESSONS, lesson
from render_public_tracks import INFO, group, guide_title, icon

def public_url(key):
    return "/v2-static/public-guides/"+quote(key,safe="/")+".html"

def render(key,base):
    slug=key.split("/",1)[0]
    track=INFO[slug][0]
    title=guide_title(key)
    track_link="/v2-static/public-tracks/"+slug+".html"
    keys=[k for k in LESSONS if k.startswith(slug+"/")]
    groups=defaultdict(list)
    for k in keys:
        groups[group(k)].append(k)
    chapters=[]
    for chapter,items in groups.items():
        links="".join(
            f'<a href="{public_url(k)}"'+(' aria-current="page"' if k==key else '')+
            f'>{escape(guide_title(k))}</a>' for k in items
        )
        opened=" open" if key in items else ""
        chapters.append(f'<details class="public-course-chapter"{opened}><summary>{escape(chapter)}</summary><div>{links}</div></details>')
    topics="".join(chapters)
    position=keys.index(key)
    siblings="".join(
        f'<a href="{public_url(keys[i])}"><small>{label}</small><strong>{escape(guide_title(keys[i]))}</strong></a>'
        for label,i in (("Previous guide",position-1),("Next guide",position+1)) if 0<=i<len(keys)
    )
    related=f'<nav class="public-guide-neighbors" aria-label="Nearby study guides">{siblings}</nav>' if siblings else ""
    intro=escape(LESSONS[key]["concept"].split(". ",1)[0].rstrip(".")+".")
    body=lesson(key)
    content=f'''<div class="public-program public-study">
    <div class="public-flow-wrap">
        <nav class="program-breadcrumb" aria-label="Breadcrumb"><a href="/learning-introduction">{icon("arrow-left")} Learning Hub</a>{icon("chevron-right")}<a href="{track_link}">{escape(track)}</a>{icon("chevron-right")}<span aria-current="page">{escape(title)}</span></nav>
        <header class="public-study-track"><span class="public-track-icon">{icon("layers")}</span><div><strong>{escape(track)}</strong><small>Public Study Guide · {position+1} of {len(keys)}</small></div><a class="public-flow-text-link" href="{track_link}">Back to track</a></header>
        <div class="public-study-grid">
            <div class="public-study-switch" role="group" aria-label="Study Guide view" hidden>
                <button type="button" data-public-guide-view="lesson" aria-controls="public-lesson" aria-pressed="true">{icon("book-open")} Lesson</button>
                <button type="button" data-public-guide-view="topics" aria-controls="public-guide-topics" aria-pressed="false">{icon("file-text")} Topics</button>
            </div>
            <aside class="public-guide-side" id="public-guide-topics">
                <h2>{icon("book-open")} Course topics</h2>
                <label class="program-search public-guide-search" hidden><span class="sr-only">Search course topics</span>{icon("search")}<input type="search" maxlength="100" placeholder="Search course topics"></label>
                <p class="public-guide-empty" role="status" hidden>No matching topics.</p>
                <nav aria-label="Course topics">{topics}</nav>
            </aside>
            <div class="public-guide-main" id="public-lesson">
                <header class="public-guide-title"><div><p class="public-flow-kicker">Study Guide</p><h1>{escape(title)}</h1><p>{intro}</p></div>
                <button class="program-secondary public-guide-share" type="button" data-public-guide-share hidden>Share guide</button><p class="public-guide-status" data-public-guide-status role="status" hidden></p></header>
                {body}
                {related}
            </div>
        </div>
        <section class="program-footer-cta public-guide-next"><div><h2>Ready for interview practice?</h2><p>Read the guide publicly, then sign in to start this topic interview.</p></div><a class="public-flow-button" href="/learning-introduction">Explore study topics</a></section>
    </div>
    <script defer src="/v2-static/public-study-guide.js"></script>
</div>'''
    return base.replace("{{TITLE}}",escape(title)).replace("{{CONTENT}}",content)

def main():
    base=(ROOT/"app/templates/public-base.html").read_text(encoding="utf8")
    assert base.count("{{CONTENT}}")==1
    folder=ROOT/"app/static/public-guides"
    for key in LESSONS:
        f=folder/(key+".html")
        if f.exists() and any(marker in f.read_text(encoding="utf-8") for marker in ('data-learning-export="35"','data-learning-export="15-public"')):
            continue
        f.parent.mkdir(parents=True,exist_ok=True)
        doc=render(key,base)
        assert "{{" not in doc
        f.write_text(doc,encoding="utf8")
    print(f"Rendered {len(LESSONS)} public Study Guides.")

if __name__=="__main__":
    main()
