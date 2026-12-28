
"""Render the public track overviews from the existing local Study Guide catalogue."""
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import quote
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.modules.learning.catalog import BY_SLUG
from app.modules.learning.lessons import LESSONS
from app.modules.learning.planned_topics import find_topic
from app.seo import metadata, PLANNED_TRACKS

INFO={
    "software-engineering":("Software Engineering — OOP & Design","Core track","layers","Study objects, APIs, databases, testing, and other software engineering fundamentals."),
    "web-development":("Web Development","Core track","globe","Study accessible interfaces, JavaScript, and the HTTP basics behind web apps."),
    "data-science-ai":("Data Science & AI","Specialized track","database","Review data queries, joins, and the Python techniques used to prepare data."),
    "hr-general":("HR & General","Communication track","briefcase","Practice clear answers about how you work, with concrete examples."),
    "behavioral":("Behavioral Interviews","Communication track","users","Prepare examples of collaboration, conflict resolution, ownership, and problem-solving."),
    "cybersecurity":("Cybersecurity","Planned track","shield","This track does not have published study guides yet."),
    "university-admission":("University Admissions","Planned track","graduation-cap","This track does not have published study guides yet."),
}

def icon(name):
    return f'<svg aria-hidden="true" focusable="false" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><use href="/v2-static/public-learning-icons.svg#{name}"/></svg>'

def guide_title(key):
    return {"software-engineering/encapsulation":"Encapsulation & Access Control",
            "data-science-ai/joins":"SQL Joins"}.get(key,LESSONS[key]["title"])

def label(n,singular,plural=None):
    return f'{n} {singular if n==1 else (plural or singular+"s")}'

def group(key):
    slug,topic=key.split("/",1)
    path=find_topic(slug,topic)
    chapter=path[0].title if len(path)>1 else "Topic guides"
    return {"Object-oriented programming":"OOP Foundations","Software engineering":"Testing and Engineering Workflow"}.get(chapter,chapter)

def render(slug,base):
    title,kind,art,description=INFO[slug]
    guides=[k for k in LESSONS if k.startswith(slug+"/")]
    groups=defaultdict(list)
    for slot,key in enumerate(guides,1):
        groups[group(key)].append((slot,key))
    e=escape
    def content_href(key):return "/v2-static/public-guides/"+quote(key,safe="/")+".html"
    chapters=[]
    chips=['<button type="button" data-track-group="" aria-pressed="true">All topics</button>']
    for j,(chapter,pairs) in enumerate(groups.items(),1):
        tag=f"chapter-{j}"
        chips.append(f'<button type="button" data-track-group="{tag}" aria-pressed="false">{e(chapter)}</button>')
        cards=[]
        for n,key in pairs:
            row=LESSONS[key]
            name=guide_title(key)
            deck=row["concept"].split(". ",1)[0].rstrip(".")+"."
            cards.append(f'''<article class="program-topic-card" data-program-topic data-flow-reveal>
  <p class="program-topic-meta">{n:02d} · Study guide</p>
  <h3>{e(name)}</h3><p>{e(deck)}</p>
  <div class="program-topic-actions">
    <a class="program-secondary" href="{e(content_href(key),quote=True)}" aria-label="Read guide: {e(name,quote=True)}">{icon("book-open")} Read guide</a>
  </div>
</article>''')
        chapters.append(f'''<section class="program-chapter" data-program-group="{tag}" aria-labelledby="{tag}">
  <div class="program-chapter-head"><div><p>CHAPTER {j:02d}</p><h2 id="{tag}">{e(chapter)}</h2></div><span>{label(len(pairs),"topic")}</span></div>
  <div class="program-topic-grid">{''.join(cards)}</div>
</section>''')
    first=guides[0] if guides else None
    toolbar=f'''<div class="program-filterbar" data-program-filterbar hidden>
        <label class="program-search"><span class="sr-only">Search this track</span>{icon("search")}<input id="program-topic-search" type="search" placeholder="Search topics…" maxlength="100"></label>
        <div class="program-filters" role="group" aria-label="Filter by chapter">{''.join(chips)}</div>
        <p data-program-count role="status"></p>
      </div><p class="program-empty" data-program-empty hidden>No topics match. Try a different search or chapter.</p>''' if guides else ""
    actions=(f'<a class="public-flow-button" href="{e(content_href(first),quote=True)}">Start first guide {icon("arrow-right")}</a>'
             ) if first else '<a class="public-flow-button" href="/learning-introduction#categories">Browse available tracks</a>'
    foot=('<section class="program-footer-cta"><div><h2>Keep learning at your pace</h2><p>Read guides without signing in. Select Practice topic when you are ready.</p></div><a class="public-flow-button" href="/learning-introduction">Explore study topics</a></section>') if guides else ""
    main=f'''<div class="public-program">
    <div class="public-flow-wrap">
      <nav class="program-breadcrumb" aria-label="Breadcrumb"><a href="/learning-introduction">{icon("arrow-left")} Learning Hub</a>{icon("chevron-right")}<span aria-current="page">{e(title)}</span></nav>
      <section class="program-hero public-flow-backdrop" aria-labelledby="program-title">
        <span class="public-track-icon">{icon(art)}</span>
        <div><p class="public-flow-kicker">{e(kind)}</p><h1 id="program-title">{e(title)}</h1><p>{e(description)}</p>
          <div class="program-meta"><span>{icon("book-open")} {label(len(groups),"chapter")}</span><span>{icon("file-text")} {label(len(guides),"study guide")}</span><span>{icon("clock")} Self-paced</span></div>
        </div>
        <div class="program-hero-actions">{actions}</div>
      </section>
      {toolbar}
      <div class="program-chapters">{''.join(chapters)}</div>
      {foot}
    </div>
    <script defer src="/v2-static/public-track-ui.js"></script>
</div>'''
    doc=base.replace("{{TITLE}}",e(title)).replace("{{CONTENT}}",main)
    doc=doc.replace('<meta name="description" content="Learn with InterviewCrest public study guides and private interview practice.">',"")
    return doc.replace("</head>",metadata("/v2-static/public-tracks/"+slug+".html",title,description,allowed=slug not in PLANNED_TRACKS)+"</head>",1)

def main():
    base=(ROOT/"app/templates/public-base.html").read_text(encoding="utf-8")
    assert base.count("{{CONTENT}}")==1
    for slug in INFO:
        assert slug in BY_SLUG
    folder=ROOT/"app/static/public-tracks"
    folder.mkdir(exist_ok=True)
    for slug in INFO:
        path=folder/(slug+".html")
        if path.exists() and 'data-learning-export="36"' in path.read_text(encoding="utf-8"):
            continue
        html=render(slug,base)
        assert "{{" not in html
        path.write_text(html,encoding="utf-8")
    print(f"Rendered {len(INFO)} public track pages.")

if __name__=="__main__":
    main()
