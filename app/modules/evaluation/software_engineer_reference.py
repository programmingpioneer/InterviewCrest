"""Conservative reference checks for new Software Engineer guest sessions.

Recognize explicit claims, not isolated terminology. Evidence is a verbatim
passage of submitted text. This is a versioned reference rubric, not a
semantic hiring assessment or a replacement for independent review.
"""
import re
from app.modules.evaluation.reference import NO_ANSWER, normalize
from app.modules.evaluation.claim_evidence import clauses, first, has, DENIAL, INJECTION

VERSION = "software-engineer-reference-v4"
RULES = {
    "software-engineering/encapsulation": (
        "A reservation system accepts a seat quantity. What should happen if a caller requests negative two seats, and what must remain true afterward?",
        "seat-invariant",
    ),
    "software-engineering/testing": (
        "A scholarship accepts scores of at least 80. Which boundary test catches a mistaken greater-than comparison, and what should it assert?",
        "inclusive-boundary",
    ),
    "software-engineering/version-control": (
        "A test passed last week but fails today. How would you identify the first commit that caused the regression?",
        "git-regression",
    ),
}

NEGATIVE = r"(?:negative|minus\s+two|below zero|less than zero|-\s*2)"
SEAT_OBJECT = r"(?:seats?|quantit(?:y|ies)|amounts?|reservations?|requests?|input|values?)"
INVENTORY = r"\b(?:inventory|available seats?|seat count|count|capacity|state)\b"
BOUNDARY = r"\b80\b"
BAD_BOUNDARY = r"\b(?:reject(?:ed|s)?|fail(?:s|ed)?|ineligible|not eligible|not qualify|not accepted|false)\b"
GOOD_BOUNDARY = r"\b(?:eligible|eligibility|qualif(?:y|ies)|accept(?:ed|s)?|pass(?:es)?|true)\b"
COMMIT = r"\b(?:commits?|revisions?|history)\b"

def seat_checks(parts):
    bad_allow = any(has(r"\b(?:allow|accept|permit|approve)\b.{0,30}"+NEGATIVE,c) and not has(r"\b(?:do not|don't|never|cannot|can't|not allow)\b",c) for c in parts)
    reject = "" if bad_allow else first(parts,lambda c:has(NEGATIVE+r"\s+"+SEAT_OBJECT+r"\b",c) and (
        has(r"\b(?:reject|refuse|disallow|return an error for|raise (?:an? )?(?:error|valueerror) for)\b",c)
        or has(r"\b(?:do not allow|don't allow|never allow|not accept)\b",c)))
    validate = first(parts,lambda c:has(r"\b(?:check|validate|verify|ensure)\b",c) and
        has(r"\b(?:quantity|amount|input|availability|positive|requested|request|capacity)\b",c) and
        has(r"\bbefore\s+(?:updat\w*|chang\w*|mutat\w*|modif\w*|reserv\w*|decrement\w*)\b",c) and not has(DENIAL,c))
    preserve = first(parts,lambda c:has(INVENTORY,c) and (
        has(r"\b(?:leave|keep|preserve|remain|stays?|must remain)\b.{0,80}\b(?:unchanged|as (?:it|they) (?:was|were)|intact|the same)\b",c)
        or has(r"\b(?:should|must|will)\s+be\s+(?:exactly\s+)?what\s+it\s+was\s+before\b",c)
        or has(r"\bwithout\s+(?:changing|modifying|updating|mutating|decrementing)\b",c)
        or has(r"\b(?:no change to|do not change|don't change|does not change)\b",c)))
    return [reject,validate,preserve]

def boundary_checks(parts):
    def code(c):
        return has(r"\bassert\s+\w+\s*\(\s*80\s*\)",c)
    def boundary_input(c):
        return code(c) or has(r"\b(?:test\s+)?input\s+is\s+(?:exactly\s+)?80\b",c) or has(r"\b(?:test|run|check|assert|verify)(?:\s+(?:a|the|at|with|for|score|of|input|value|exactly))*\s+80\b",c) or has(r"\b(?:input|score)\s+(?:of\s+)?80\b.{0,35}\b(?:test|assert|verify)\b",c) or has(r"\bassert\b.{1,75}\bscore\s+of\s+80\b",c)
    def bad(c):
        return has(BOUNDARY,c) and has(BAD_BOUNDARY,c)
    def assertion(c):
        return code(c) and has(r"\btrue\b",c) or has(r"\b(?:assert|expect|verify|check)\s+(?:(?:that|the|applicant|candidate|it|is|will be|should be|result)\s+)*"+GOOD_BOUNDARY,c)
    def affirmative(c):
        return assertion(c) or has(r"\b80\b.{0,45}\b(?:(?:should|must|will|is)\s+(?:be\s+)?"+GOOD_BOUNDARY+r"|qualifies|passes)\b",c)
    wrong = any(bad(c) for c in parts)
    boundary=first(parts,boundary_input)
    inclusive="" if wrong else first(parts,lambda c:has(BOUNDARY,c) and affirmative(c))
    expected="" if wrong else first(parts,lambda c:has(BOUNDARY,c) and assertion(c))
    return [boundary,inclusive,expected]

def git_checks(parts):
    known=first(parts,lambda c:has(COMMIT,c) and has(r"\b(?:mark|identify|find|select|choose|start from|start with|locate|use)\b",c)
        and has(r"\b(?:known good|good|passing|working|passed)\b",c) and has(r"\b(?:known bad|bad|failing|failed)\b",c) and not has(DENIAL,c))
    bisect=first(parts,lambda c:(
        has(r"\b(?:use|try|run|start|execute|perform)\s+(?:a\s+)?(?:git\s+)?bisect\b",c)
        or has(r"\bgit\s+bisect\s+start\b",c)
        or has(r"\bbinary search\s+(?:(?:the|those|through|across|over)\s+)?(?:commits?|revisions?|history)\b",c)) and not has(DENIAL,c))
    verify=first(parts,lambda c:has(COMMIT,c) and has(r"\b(?:run|rerun|execute|reproduce|confirm|verify|test)\b",c)
        and has(r"\b(?:failing test|regression test|first bad|first offending|first failure|each intermediate|each candidate|reproduce the failure|confirm it fails|confirm the test fails)\b",c)
        and not has(DENIAL,c))
    return [known,bisect,verify]

CHECKERS={"seat-invariant":seat_checks,"inclusive-boundary":boundary_checks,"git-regression":git_checks}

def detect_software_engineer(answer, question):
    rule=question.get("reference_rule")
    if rule not in CHECKERS or len(question.get("checks",[]))!=3:
        raise ValueError("Unknown Software Engineer reference rule")
    clean=normalize(answer)
    no_answer=bool(NO_ANSWER.match(clean) or has(INJECTION,clean) or len(re.findall(r"\w+",clean))<2)
    excerpts=["","",""] if no_answer else CHECKERS[rule](clauses(answer))
    checks=[{"label":check["label"],"detected":bool(evidence),"evidence":evidence}
            for check,evidence in zip(question["checks"],excerpts)]
    matched=sum(c["detected"] for c in checks)
    return {"matched":matched,"total":len(checks),"score":round(matched*100/len(checks)),
            "checks":checks,"noEvidence":no_answer or matched==0,"rubric_version":VERSION}

TIPS={
    "seat-invariant":(
        "Reject a negative reservation quantity with an explicit validation error.",
        "Validate the requested quantity and availability before mutating seat inventory.",
        "Keep the seat count unchanged when validation fails; preserve the inventory invariant.",
    ),
    "inclusive-boundary":(
        "Test the exact boundary: score 80.",
        "At least 80 means a score of exactly 80 must qualify.",
        "Assert that the applicant at score 80 is eligible, so a strict greater-than implementation fails the test.",
    ),
    "git-regression":(
        "Identify a previously passing commit and a known failing commit to bound the regression.",
        "Use git bisect or a binary search across the bounded commit history.",
        "Run the same regression test at each candidate commit and reproduce the first bad result.",
    ),
}

def reference_tip(question,coverage):
    missing=[tip for tip,check in zip(TIPS[question["reference_rule"]],coverage["checks"]) if not check["detected"]]
    return " ".join(missing[:2]) if missing else "The reference points were detected. Strengthen the answer with a specific example and explain how you would verify it."
