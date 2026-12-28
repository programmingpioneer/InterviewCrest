"""Public SEO inventory. Only approved public pages are eligible for indexing."""
from html import escape
import os
from app.modules.interviews.editorial import EDITORIAL
from urllib.parse import urlsplit

DESCRIPTIONS={
 "/":"Try a free guest mock interview, get a quick score, and save your detailed feedback with a free account.",
 "/feedback":"Explore real reference scoring examples, answer evidence and interview feedback.",
"/role-tracks":"Browse supported interview roles, sample reference questions and seniority options.",
 "/features":"Explore role-specific interview practice, concise interview articles, and evidence-backed feedback.",
 "/how-it-works":"Choose a role, answer interview questions aloud or in writing, and review your practice feedback.",
 "/articles":"Explore original interview preparation guides, realistic examples, practice exercises and curated references.",
 "/help":"Find help using InterviewCrest study guides, voice practice, account access and interview results.",
 "/privacy":"Understand how InterviewCrest handles account information, saved answers and local audio and video.",
 "/terms":"Read the terms for using InterviewCrest learning and interview practice.",
 "/contact":"Find the official contact options for InterviewCrest support.",
 "/cookies":"Learn how InterviewCrest uses session cookies and browser storage.",
 "/interview/permissions":"Learn how to grant microphone access safely for InterviewCrest voice practice.",
 "/interview/devices":"Prepare your microphone and camera for InterviewCrest voice practice.",
 "/about":"Learn about InterviewCrest, a free interview practice and feedback platform."
}
DESCRIPTIONS.update({"/articles/"+key: guide["description"] for key,guide in EDITORIAL.items()})
PRIVATE_PREFIXES=("/api/","/docs","/redoc","/openapi.json","/v2-static/studio-preview","/preview","/topic-interview","/role-interview","/dashboard","/profile","/settings","/saved-topics","/saved-questions","/my-progress",
 "/login","/register","/verify-email","/forgot-password","/reset-password","/interview/setup","/interview/room","/interview/results","/interview/history","/learning-hub","/guest")

def public_origin():
    raw=os.environ.get("IC_PUBLIC_SITE_URL","").strip()
    if not raw:return None
    try:
        u=urlsplit(raw)
        if (u.scheme!="https" or not u.hostname or u.username or u.password or u.query or u.fragment or
            u.path not in ("","/") or u.hostname in ("localhost","127.0.0.1","::1","testserver")):
            return None
        # Only an explicitly configured origin; never build canonicals from an inbound Host header.
        if u.port not in (None,443):return None
        return "https://"+u.hostname
    except ValueError:return None

def public_paths():
    return sorted(DESCRIPTIONS)

def indexable(path):
    return path in DESCRIPTIONS

def private_path(path):
    if path.casefold().startswith("/v2-static/studio-preview/"):return True
    return any(path==p or path.startswith(p+"/") or p.endswith("/") and path.startswith(p) for p in PRIVATE_PREFIXES)

def metadata(path,title,description=None, *, allowed=True, article=False):
    desc=description or DESCRIPTIONS.get(path,"InterviewCrest learning and interview practice.")
    tags=[f'<meta name="description" content="{escape(desc,quote=True)}">',
          '<meta name="robots" content="'+('index,follow' if allowed else 'noindex,nofollow')+'">']
    if allowed:
        canonical=(public_origin() or "")+path
        tags += [f'<link rel="canonical" href="{escape(canonical,quote=True)}">',
                 f'<meta property="og:title" content="{escape(title,quote=True)} | InterviewCrest">',
                 f'<meta property="og:description" content="{escape(desc,quote=True)}">',
                 '<meta property="og:type" content="'+('article' if article else 'website')+'">']
        if public_origin():tags.append(f'<meta property="og:url" content="{escape(canonical,quote=True)}">')
    return "".join(tags)

def robots_text():
    origin=public_origin()
    if not origin:return "User-agent: *\nDisallow: /\n"
    rules="User-agent: *\n"+"".join(f"Disallow: {p}\n" for p in PRIVATE_PREFIXES)
    return rules+f"Sitemap: {origin}/sitemap.xml\n"

def sitemap_xml():
    origin=public_origin()
    if not origin:return None
    paths="".join(f"<url><loc>{escape(origin+path)}</loc></url>" for path in public_paths())
    return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+paths+"</urlset>"
