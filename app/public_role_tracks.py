"""Source Stitch role tracks: real catalogue, reference prompts and safe setup links."""
from html import escape
from urllib.parse import urlencode
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES, LEVELS, fallback_questions
from app.modules.interviews.guest_routes import template, roles
from app.modules.interviews.history import fill
from app.public_exact import render_exact_public

# Source card order, extended to every supported role; descriptive topics,
# not invented role-specific grading claims. Prompt and criterion tags
# come directly from the same reference catalogue as Configure.
TRACKS={
 "software-engineering":("eng-data","Core software engineering, logic & systems","code-xml"),
 "frontend":("eng-data","Interfaces, accessibility & performance","layout-dashboard"),
 "data-analyst":("eng-data","SQL reasoning, data quality & metrics","chart-line"),
 "product-manager":("product-finance","Product decisions, metrics & prioritization","briefcase-business"),
 "financial-analyst":("product-finance","Budget variance, forecasting & reconciliation","chart-column-increasing"),
 "customer-support":("support-health","Customer conversations, ownership & escalation","headset"),
 "medical-officer":("support-health","Clinical communication & handover","clipboard-check"),
 "backend":("eng-data","APIs, reliability & backend systems","cpu"),
 "data-scientist":("eng-data","Model evaluation, data drift & validation","activity"),
 "civil-engineer":("eng-data","Site coordination, quality & specifications","wrench"),
 "sales-executive":("product-finance","Discovery, objections & customer value","users"),
 "general-hr":("support-health","Behavioral responses, decisions & examples","message-square"),
}

def role_catalog(request):
    if request is None or not hasattr(request.app.state,"session_factory"):
        return dict(GUEST_ROLE_NAMES)
    with request.app.state.session_factory() as db:
        return {role.slug:role.name for role in roles(db)}

def role_tracks_page(request=None):
    available=role_catalog(request)
    cards=[]
    for index,(slug,(domain,description,icon)) in enumerate(TRACKS.items()):
        if slug not in available:continue
        q=fallback_questions(slug,"balanced","")[0]
        tags="".join('<span class="px-3 py-1 rounded-full bg-surface-alt font-body text-label-sm text-ink">'+escape(check["label"])+'</span>' for check in q["checks"])
        values={
            "DOMAIN":domain,"SLUG":slug,"ROLE_NAME":available[slug],"ROLE_DESCRIPTION":description,"ICON":icon,
            "ICON_TONE":"bg-cobalt-soft text-cobalt" if index%2==0 else "bg-teal-soft text-teal",
            "PROMPT":q["text"],"SETUP_URL":"/guest/setup?"+urlencode({"role":slug,"level":"mid"}),
        }
        cards.append(fill(template("stitch-role-track-card.html"),{**{k:escape(str(v),quote=True) for k,v in values.items()},"TAGS":tags}))
    options='<option value="">Choose a supported role</option>'+''.join(f'<option value="{escape(slug,quote=True)}">{escape(name)}</option>' for slug,name in available.items())
    levels=''.join(f'<option value="{escape(v,quote=True)}"{" selected" if v=="mid" else ""}>{escape(label)}</option>' for v,label in LEVELS.items())
    content=fill(template("stitch-role-tracks-content.html"),{"ROLE_CARDS":"".join(cards),"TOTAL":str(len(cards)),"ROLE_OPTIONS":options,"LEVEL_OPTIONS":levels})
    return render_exact_public("/role-tracks","Role Tracks","role-tracks",content,
        '<link rel="stylesheet" href="/v2-static/stitch-role-tracks-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-role-tracks.css?v=mobile-20261227">',
        '<script src="/v2-static/stitch-role-tracks.js?v=1" defer></script>')
