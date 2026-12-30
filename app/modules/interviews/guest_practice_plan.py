"""Private, read-only practice suggestions from recorded interview evidence.

Examples are fill-in structures, not model answers or claimed experience.
No provider call, new assessment, or modification of saved results occurs.
"""
import re

_FILLERS = re.compile(r"\b(?:um+|uh+|erm+|hmm+)\b", re.I)


def answer_drill(row, question):
    """Return a single actionable drill and the reason for it."""
    if row.get("planned") or (not row.get("text") and not row.get("skipped")):
        return None
    kind = question.get("kind")
    example = "My approach is [action] because [reason]. For example, [real situation]. I would verify it by [check]."
    if kind == "closing":
        example = "I want to improve [skill]. My next step is [action], and I will check progress by [measure]."
    if row.get("skipped"):
        return (1, 0, "No captured answer", "No spoken answer was saved for this turn.",
                "Try this question again aloud. Start with one direct point, then explain it.",
                example, "Capture one complete spoken answer.")
    coverage = row.get("coverage") or {}
    gaps = [c["label"] for c in coverage.get("checks", [])
            if c.get("detected") is False and c.get("label")]
    if gaps:
        focus = "; ".join(gaps[:3])
        return (0, -len(gaps), "Reference points to revisit",
                "Not demonstrated by saved reference checks: " + focus + ". This does not prove the answer was wrong.",
                "Review " + focus + ". Explain how it applies to this question and how you would verify it.",
                "To address "+gaps[0]+", I would [specific action] because [reason]. I would check [observable result].",
                "Address the listed reference points in your own words.")
    coaching = row.get("coaching") or {}
    clarity = row.get("clarity") or {}
    advice = clarity.get("feedback") or coaching.get("next_step") or row.get("improvement")
    if advice:
        return (2, 0, "Answer coaching", "Saved transcript coaching is available.",
                advice, example, "Apply the suggested change and compare your next transcript.")
    fillers = len(_FILLERS.findall(row["text"])) if row.get("capture") == "voice" else 0
    if fillers:
        return (3, -fillers, "Delivery practice",
                f"{fillers} literal filler token(s) captured; recognition may omit tokens.",
                "Try a short silent pause instead of a filler, then finish the thought.",
                example, "Compare captured filler tokens across your own repeat answers.")
    return (4, 0, "Refine your explanation",
            "No missing reference points were recorded." if coverage.get("total") else
            "No assessed reference gap is available for this answer.",
            "Give a direct answer, then support it with your own example and verification.",
            example, "Practise a concise, specific example without inventing experience.")


def practice_drills(state):
    """Rank distinct answered/skipped turns, worst recorded gaps first."""
    answers = state.get("answers") or []
    if not any(row.get("text") and not row.get("skipped") for row in answers):
        return []
    ranked = []
    for i, (row, question) in enumerate(zip(answers, state.get("questions") or []), 1):
        drill = answer_drill(row, question)
        if drill:
            ranked.append((drill[0], drill[1], i, drill[2:]))
    ranked.sort(key=lambda d: d[:3])
    return [(i, *details) for _, _, i, details in ranked[:3]]
