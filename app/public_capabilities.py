"""Original Stitch public Capabilities page, with truthful product evidence."""
from types import SimpleNamespace
from html import escape
from app.public_exact import render_exact_public
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill
from app.modules.interviews.guest_content import fallback_questions
from app.modules.interviews.guest import make_answer

SAMPLE="COUNT(*) counts every row. COUNT(score) counts only non-null values."

def capabilities_page():
    question=fallback_questions("data-analyst","balanced","")[0]
    sample=make_answer(question,SimpleNamespace(text=SAMPLE,duration_ms=None,lighting=None,capture="voice"))
    coverage=sample["coverage"]
    content=fill(template("stitch-capabilities-content.html"),{
        "SAMPLE_SCORE":str(coverage["score"]),
        "SAMPLE_QUESTION":escape(question["text"]),
        "SAMPLE_ANSWER":escape(SAMPLE),
        "SAMPLE_FILLERS":"0",
    })
    return render_exact_public("/features","Capabilities","capabilities",content,
        '<link rel="stylesheet" href="/v2-static/stitch-capabilities-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-capabilities.css?v=mobile-20261227">',
        '<script src="/v2-static/stitch-capabilities.js?v=3" defer></script>')
