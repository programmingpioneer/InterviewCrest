"""The original Stitch guide reader, populated by the actual article catalogue."""
from html import escape
from app.modules.interviews.guest_content import ARTICLES, article_meta
from app.modules.interviews.guide_examples import EXAMPLES
from app.modules.interviews.editorial import EDITORIAL
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill
from app.public_exact import render_exact_public

SECTIONS=(("overview","Understand the concept"),("framework","Four key points"),("checklist","Check your answer outline"),("comparison","Weak vs. Strong answer"),("practice","Practise this skill"),("sources","Further reading"))

def icon(name):
    return f'<svg class="gr-icon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"><use href="/v2-static/ic-lucide-icons.svg#{name}"></use></svg>'

def topics(current):
    rows=[]
    for slug,a in ARTICLES.items():
        active=slug==current
        links=[]
        if not active:
            links.append(f'<a class="subtopic-link px-3 py-1.5 rounded-md font-body text-label-sm text-cobalt" href="/articles/{slug}">Open guide</a>')
        for index,(anchor,title) in enumerate(SECTIONS,1):
            href=("" if active else "/articles/"+slug)+"#"+anchor
            links.append(f'<a data-section="{anchor}" class="subtopic-link px-3 py-1.5 rounded-md font-body text-label-sm text-ink-muted hover:text-ink hover:bg-canvas" href="{href}">{index}. {escape(title)}</a>')
        tone="bg-cobalt-soft text-cobalt" if active else "text-ink hover:bg-canvas"
        rows.append(f'<div data-guide-slug="{slug}" data-search="{escape(a[0]+" "+article_meta(slug)["category"],quote=True)}" class="topic-group flex flex-col gap-1.5 pt-2 border-t border-border-hairline"><button type="button" aria-expanded="{str(active).lower()}" aria-controls="topic-list-{slug}" class="topic-toggle w-full text-left px-3.5 py-2.5 rounded-lg {tone} font-heading text-label-sm flex items-center justify-between gap-2"><span>{escape(a[0])}</span>{icon("chevron-down")}</button><nav id="topic-list-{slug}" {"hidden" if not active else ""} class="topic-sublist pl-3 flex flex-col gap-1 border-l border-border-hairline ml-4 py-1" aria-label="Sections in {escape(a[0],quote=True)}">{"".join(links)}</nav></div>')
    return "".join(rows)

def guide_reader(slug):
    title,description,lesson,before,after,_=ARTICLES[slug]
    meta=article_meta(slug);keys=list(ARTICLES);index=keys.index(slug)
    editorial=EDITORIAL[slug]
    names=editorial["labels"]
    tones=("bg-canvas border-border-hairline","bg-canvas border-border-hairline","bg-cobalt-soft border-cobalt/30","bg-teal-soft border-teal/30")
    pillars="".join(f'<div class="p-4 rounded-lg border {tone} flex flex-col gap-1.5"><span class="font-mono text-mono-sm text-ink-muted">{i+1:02}</span><span class="font-heading text-label-md text-ink">{escape(names[i])}</span><span class="font-body text-body-sm text-ink-muted">{escape(point)}</span></div>' for i,(point,tone) in enumerate(zip(meta["pillars"],tones)))
    checklist="".join(f'<li class="flex items-start gap-3"><span class="text-teal shrink-0">{icon("circle-check")}</span><span class="font-body text-body-md text-ink">{escape(point)}</span></li>' for point in meta["pillars"])
    def adjacent(i,label,icon_name):
        if not 0<=i<len(keys):return ""
        key=keys[i]
        return f'<a href="/articles/{key}" class="inline-flex items-center gap-2 font-body text-label-md text-cobalt hover:underline">{icon(icon_name)}<span>{label}: {escape(ARTICLES[key][0])}</span></a>'
    sections="".join(
        '<div class="ic-editorial-chapter"><h3>'+escape(heading)+'</h3>'+
        "".join('<p>'+escape(paragraph)+'</p>' for paragraph in paragraphs)+'</div>'
        for heading,paragraphs in editorial["sections"])
    drills="".join('<li>'+escape(step)+'</li>' for step in editorial["drill"])
    sources="".join(
        '<li><a href="'+escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer">'+
        escape(name)+' '+icon("arrow-up-right")+'</a></li>' for name,url in editorial["sources"])
    ex=EXAMPLES.get(slug)
    values={"SLUG":slug,"TITLE":title,"DESCRIPTION":description,"LESSON":lesson,"BEFORE":before,"AFTER":after,
            "CATEGORY":meta["category"],"MINUTES":str(meta["minutes"]),"LEVEL":meta["level"],"NUMBER":str(index+1),
            "TOTAL":str(len(keys)),"SECTION_COUNT":str(len(SECTIONS)),"PROMPT":meta["prompt"],"TIP":meta["tip"],"ANALYSIS":editorial["analysis"],
            "EXAMPLE_FILE":ex["file"] if ex else "answer_outline.txt",
            "OUTLINE":"\n".join(ex["code"]) if ex else "\n".join(f"{i}. {point}" for i,point in enumerate(meta["pillars"],1)),
            "OUTLINE_NOTE":"Illustrative code, not executed here. Use the checklist to review the concept." if ex else "Review your response against these points."}
    content=fill(template("stitch-guide-reader.html"),{
        **{k:escape(v,quote=True) for k,v in values.items()},"TOPICS":topics(slug),"PILLARS":pillars,"CHECKLIST":checklist,
        "EDITORIAL_SECTIONS":sections,"DRILLS":drills,"SOURCES":sources,"PREV_LINK":adjacent(index-1,"Previous","arrow-left"),"NEXT_LINK":adjacent(index+1,"Next","arrow-right")})
    return render_exact_public("/articles/"+slug,title,"guide-reader",content,
        '<link rel="stylesheet" href="/v2-static/stitch-guide-reader-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-guide-reader.css?v=editorial-20261227">',
        '<script src="/v2-static/stitch-guide-reader.js?v=feedback-20261227" defer></script>',article=True)
