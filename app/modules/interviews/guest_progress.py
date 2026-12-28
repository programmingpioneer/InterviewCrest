"""Versioned, like-for-like guest history comparison; no aggregate hiring score."""
from itertools import groupby
import json

# Older records lacking an explicit scorer version cannot be compared safely.
SCORE_VERSIONS = frozenset({"reference-coverage-v2", "data-analyst-reference-v3",
                            "software-engineer-reference-v3", "web-developer-reference-v3", "extended-reference-v1",
                            "data-analyst-reference-v4", "software-engineer-reference-v4", "web-developer-reference-v4",
                            "extended-reference-v2", "frontend-spoken-v3", "web-developer-reference-v5", "web-developer-reference-v6"})

def comparison_key(role_id, state, pending):
    """Return an immutable identity for a complete, comparable reference plan.

    Dynamic unscored follow-up choices do not change the assessed plan; their
    underlying planned probe pair must still match. Different scores are not a
    reason to change the identity. Unknown, expired-but-unresolved reviews,
    adaptive scoring, incomplete attempts and skipped answers are excluded.
    """
    if pending or not state.get("finished") or state.get("duration_seconds") not in (60,300,900):
        return None
    questions, answers = state.get("questions", []), state.get("answers", [])
    if not questions or len(questions) != len(answers):
        return None
    identity = []
    for q, row in zip(questions, answers):
        if row.get("skipped") or not row.get("text", "").strip() or row.get("review_until") or row.get("review_job_until"):
            return None
        source, coverage = q.get("source"), row.get("coverage")
        if source == "reference" or (source in {"practice","follow-up"} and q.get("extended_rule")):
            if not isinstance(coverage, dict) or row.get("review_source") != "reference" or coverage.get("rubric_version") not in SCORE_VERSIONS:
                return None
            checks, captured = q.get("checks"), coverage.get("checks")
            if not checks or not isinstance(captured, list) or len(checks)!=len(captured):
                return None
            if not all(c.get("label")==x.get("label") and isinstance(x.get("detected"),bool)
                       and (not x["detected"] or bool(x.get("evidence"))) for c,x in zip(checks,captured)):
                return None
            if coverage.get("total") != len(checks) or coverage.get("matched") != sum(c["detected"] for c in captured):
                return None
            identity.append(("reference", q.get("text"), q.get("extended_rule") or q.get("reference_rule"),
                             coverage["rubric_version"], json.dumps(checks,sort_keys=True,separators=(",",":"))))
        elif source in {"practice","follow-up","closing"} and state.get("duration_seconds")==900 and coverage is None:
            if source == "follow-up":
                # The branch is deliberately unscored. Compare the plan, not
                # the chosen branch; changed probe options define a new plan.
                partial, strong = q.get("probe_partial"), q.get("probe_strong")
                if not partial or not strong or q.get("text") not in (partial,strong,"Let's approach that from another angle. "+partial):
                    return None
                prompt = (q.get("parent_index"), partial, strong)
            else:
                prompt = q.get("text")
            identity.append((source,q.get("kind"),prompt,None if source=="follow-up" else q.get("guidance")))
        else:
            return None
    if not any(q[0]=="reference" for q in identity):
        return None
    return (role_id,state.get("role_slug"),state.get("role"),state.get("level"),state.get("focus"),
            state.get("article"),state.get("article_focus"),state["duration_seconds"],state.get("answer_clock"),tuple(identity))


def previous_comparisons(entries):
    """For each eligible session, return (previous score, delta in points).

    Entry = (identifier, created_at, role_id, state, pending). Never compare
    against a later attempt or an attempt at the exact same timestamp.
    """
    latest, comparisons = {}, {}
    for _, same_time in groupby(sorted(entries,key=lambda entry:entry[1]),key=lambda entry:entry[1]):
        batch = {}
        for identifier, _, role_id, state, pending in same_time:
            key = comparison_key(role_id,state,pending)
            if key is None:
                continue
            covered = [row["coverage"] for row in state["answers"] if row.get("coverage") is not None]
            score = round(100*sum(c["matched"] for c in covered)/sum(c["total"] for c in covered))
            previous = latest.get(key)
            if previous is not None:
                comparisons[identifier] = (previous,score-previous)
            # If multiple indistinguishably timed attempts share a plan,
            # don't select an arbitrary one as the later baseline.
            batch[key] = score if key not in batch else None
        latest.update(batch)
    return comparisons
