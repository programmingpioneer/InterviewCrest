"""Stitch editorial directory backed by the existing article catalogue."""
from html import escape
from app.public_exact import render_exact_public
from app.modules.interviews.guest_routes import template
from app.modules.interviews.guest_content import ARTICLES, article_meta
from app.modules.interviews.history import fill

TONES = {"behavioral":"bg-teal-soft text-teal","essentials":"bg-cobalt-soft text-cobalt",
         "system":"bg-surface-alt text-ink","oop":"bg-surface-alt text-ink"}

def article_directory():
    star = ARTICLES["star"]
    featured = article_meta("star")
    cards = []
    for slug, article in ARTICLES.items():
        if slug == "star":
            continue
        meta = article_meta(slug)
        values = {"SLUG":slug,"TITLE":article[0],"DESCRIPTION":article[1],"CATEGORY":meta["category"],
                  "KEY":meta["key"],"TONE":TONES[meta["key"]],"MINUTES":str(meta["minutes"]),"LEVEL":meta["level"]}
        cards.append(fill(template("stitch-article-directory-card.html"), {k:escape(v,quote=True) for k,v in values.items()}))
    rail = []
    for slug in ("tell-me-about-yourself","why-this-role","virtual-interview","questions-to-ask"):
        meta=article_meta(slug)
        rail.append(f'<a href="/articles/{slug}" class="py-3 first:pt-0 group flex flex-col gap-1"><span class="font-mono text-mono-sm text-teal">{escape(meta["category"])} &middot; {meta["minutes"]} min</span><span class="font-heading text-label-md text-ink group-hover:text-cobalt transition-colors">{escape(ARTICLES[slug][0])}</span></a>')
    content=fill(template("stitch-article-directory.html"),{
        "TOTAL":str(len(ARTICLES)),"FEATURED_TITLE":escape(star[0]),"FEATURED_DESCRIPTION":escape(star[1]),
        "FEATURED_MINUTES":str(featured["minutes"]),"FEATURED_PROMPT":escape(featured["prompt"]),
        "FEATURED_TIP":escape(featured["tip"]),"CARDS":"".join(cards),"RAIL":"".join(rail)})
    return render_exact_public("/articles","Interview Preparation Articles","articles-directory",content,
        '<link rel="stylesheet" href="/v2-static/stitch-article-directory-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-article-directory.css?v=3">',
        '<script src="/v2-static/stitch-article-directory.js?v=1" defer></script>')
