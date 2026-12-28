"""Public scoring examples computed by the same reference checker as interviews."""
from html import escape
from types import SimpleNamespace
from app.public_exact import render_exact_public
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill
from app.modules.interviews.guest_content import fallback_questions
from app.modules.interviews.guest import make_answer

EXAMPLES = (
    ("analyst", "data-analyst", "COUNT(*) counts every row. COUNT(score) counts only non-null values."),
    ("swe", "software-engineering", "Reject the negative quantity as invalid. Validate the request before changing the inventory, leaving the seat count unchanged."),
    ("pm", "product-manager", "I would segment the funnel by onboarding step to locate the drop."),
    ("support", "customer-support", "I would listen and acknowledge the repeated issue. Then explain the next step and when I will update them."),
)

def feedback_page():
    panels = []
    for index, (key, slug, sample) in enumerate(EXAMPLES):
        question = fallback_questions(slug, "balanced", "")[0]
        answer = make_answer(question, SimpleNamespace(text=sample, duration_ms=None, lighting=None, capture="voice"))
        coverage = answer["coverage"]
        matched = [check for check in coverage["checks"] if check["detected"]]
        missing = [check["label"] for check in coverage["checks"] if not check["detected"]]
        evidence = "; ".join(check["label"] + ": " + check["evidence"] for check in matched) or "No reference criteria detected."
        improve = answer.get("improvement") or ("Include: " + ", ".join(missing) + "." if missing else "All example reference criteria detected. Practice explaining the reasoning in more detail.")
        values = {"KEY":key,"QUESTION":question["text"],"ANSWER":sample,"SCORE":str(coverage["score"]),
                  "CRITERIA":f'{coverage["matched"]} of {coverage["total"]} criteria',
                  "STRENGTH":evidence,"IMPROVEMENT":improve}
        panels.append(fill(template("stitch-feedback-panel.html"), {
            **{k:escape(v, quote=True) for k,v in values.items()}, "HIDDEN":"" if index==0 else "hidden"
        }))
    body = fill(template("stitch-feedback-content.html"), {"PANELS":"".join(panels)})
    return render_exact_public("/feedback","Feedback & Scoring","feedback",body,
        '<link rel="stylesheet" href="/v2-static/stitch-feedback-tailwind.css?v=1"><link rel="stylesheet" href="/v2-static/stitch-feedback.css?v=1">',
        '<script src="/v2-static/stitch-feedback.js?v=1" defer></script>')
