"""Conservative domain reference checks for new Data Analyst guest questions.

Not semantic grading. Credit only an explicit recognizable correct claim.
Keep original transcript excerpts and version new rules independently of legacy
reports. Unknown paraphrases need human review rather than invented evidence.
"""
import re
from app.modules.evaluation.reference import NO_ANSWER, normalize
from app.modules.evaluation.claim_evidence import clauses, first, has, DENIAL, INJECTION

VERSION = "data-analyst-reference-v4"
RULES = {
    "data-science-ai/queries": (
        "In SQL, how would you count all completed interviews and only interviews with a score? Why might those totals differ?",
        "count-semantics",
    ),
    "data-science-ai/joins": (
        "How would you include candidates with zero interviews when counting interviews per candidate in SQL?",
        "candidate-left-join",
    ),
    "data-science-ai/data-manipulation": (
        "Scores are 0, 80 and missing. How would you handle incomplete rows before reporting their mean?",
        "missing-scores",
    ),
}

STAR = r"\bcount\s*(?:\(\s*\*\s*\)|star\b|asterisk\b)"
COLUMN = r"\b(?:count\s*(?:\(\s*(?:score|scores|column|expression)\s*\)|(?:(?:the|of)\s+)?(?:score|scores|column|expression)\b)|column count\b)"
ALL = r"\b(?:all|every|each|total(?: number of)?)\s+(?:completed\s+)?(?:rows?|records?|sessions?|interviews?)\b"
NONNULL = r"\b(?:non[- ]?null|not null|with (?:a |non[- ]?null )?(?:value|score)s?|(?:actual|present|observed) scores?|graded (?:rows?|records?|sessions?|interviews?))\b"
MISSING = r"\b(?:missing|unevaluated|not evaluated|absent|incomplete)\b"
EXCLUDE = r"\b(?:ignor(?:e[sd]?|ing)|exclud(?:e[sd]?|ing)|omit(?:s|ted|ting)?|skip(?:s|ped|ping)?|does not count|doesn't count)\b"
ACTION = r"\b(?:counts?|includes?|returns?|ignores?|excludes?|omits?|skips?|counted|excluded|ignored|included|counting|use|using)\b"
LEFT = r"\bleft\s+(?:outer\s+)?join\b"
INTERVIEW_ID = r"\binterviews?(?:\s*\.\s*|\s+|_)ids?\b"

def count_checks(parts):
    star_bad = any(has(STAR,c) and (
        has(r"\bonly\s+(?:non[- ]?null|not null)",c)
        or (has(ALL,c) and has(DENIAL,c))
        or (has(EXCLUDE,c) and has(r"\bnull\b",c) and not has(ALL,c))
    ) for c in parts)
    column_bad = any(has(COLUMN,c) and not has(EXCLUDE,c) and (
        has(ALL,c) or has(r"\b(?:includes?|counts?)\b.{0,35}\b(?:missing scores?|null(?:s| values)?)\b",c))
        and not has(NONNULL,c) for c in parts)
    def strip_functions(c):
        return re.sub(COLUMN," ",re.sub(STAR," ",c,flags=re.I),flags=re.I)
    row = "" if star_bad else first(parts,lambda c:has(STAR,c) and has(ALL,c)
        and has(r"\b(?:counts?|includes?|returns?|counted|included|counting)\b",strip_functions(c)) and not has(DENIAL,c))
    nonnull = "" if column_bad else first(parts,lambda c:has(COLUMN,c) and not has(DENIAL,c) and (
        (has(NONNULL,c) and has(r"\b(?:counts?|includes?|returns?|counted|included|use|using)\b",strip_functions(c)))
        or (has(r"\b(?:ignores?|excludes?|omits?|skips?)\b",strip_functions(c)) and has(r"\bnull(?:s| values)?\b",c))
    ))
    difference = "" if column_bad else first(parts,lambda c:has(COLUMN,c) and not has(DENIAL,c) and (
        has(r"\b(?:missing|unevaluated|not evaluated|absent|no score)\b.{0,55}\b(?:are|is|means?|were|will be)\b.{0,35}"+EXCLUDE,c)
        or has(r"\b(?:ignores?|excludes?|omits?|skips?)\b.{0,40}"+MISSING,c)
    ))
    # A contextual contrast can refer back to two explicit SQL counts.
    if row and nonnull and not difference and not column_bad:
        difference=first(parts,lambda c:has(r"\b(?:without (?:a )?(?:grade|score)|ungraded|unscored|missing scores?)\b",c)
            and has(r"\b(?:first|all[- ]row|session)\s+count\b",c)
            and has(r"\b(?:but not|excluded from|does not contribute to)\s+(?:the\s+)?(?:second|score|column)\b",c))
    # The reason must be articulated beyond simply hearing both SQL function names.
    return [row,nonnull,difference]

def join_checks(parts):
    left_bad = any(has(LEFT,c) and has(r"\b(?:drops?|removes?|excludes?|loses?|only matched)\b",c) and has(r"\b(?:unmatched|candidates?|no interviews)\b",c) for c in parts)
    left = "" if left_bad else first(parts,lambda c:has(LEFT,c) and has(
        r"\b(?:use|using|would|start|choose|preserves?|keeps?|retain|from|include)\b",c) and not has(DENIAL,c))
    nullrow = first(parts,lambda c:has(r"\bnull\b",c) and (
        has(r"\b(?:right[- ]side|right row|right table|right columns)\b",c) or has(INTERVIEW_ID,c)
    ) and has(r"\b(?:is|are|be|becomes?|contains?|would|will)\b",c) and not has(r"\b(?:not null|never null|isn't null|is not null)\b",c))
    matched = first(parts,lambda c:has(r"\bcount(?:ing)?\b",c) and has(INTERVIEW_ID,c) and (
        has(r"\bcount\s*\(",c) or has(NONNULL,c) or has(r"\b(?:matched|matching)\b",c)
        or (has(r"\bcount(?:ing)?\s+(?:the\s+)?interviews?\s+ids?\b",c) and
            has(r"\b(?:i(?:'d| would)|we(?:'d| would)|gives? zero|returns? zero|yields? zero)\b",c))
    ) and not has(DENIAL,c))
    return [left,nullrow,matched]

def missing_checks(parts):
    reason = first(parts,lambda c:has(MISSING,c) and has(
        r"\b(?:investigate|find out|check|understand|identify|determine|ask|verify)\s+(?:why|the reason|the cause|whether|how|the source)\b",c) and has(r"\b(?:why|reason|cause|pending|source)\b",c) and not has(DENIAL,c))
    zero_fill = any(has(r"\b(?:replace|fill|impute|set)\b",c) and has(MISSING,c) and has(r"\bzero(?:s)?\b|\b0\b",c) and not has(r"\b(?:without|do not|don't|never|instead of|avoid)\b",c) for c in parts)
    keep = "" if zero_fill else first(parts,lambda c:has(
        r"\b(?:keep|retain|preserve|leave|store)\s+(?:(?:the|our|these|all|those)\s+)?(?:raw|original|incomplete|rows?|records?|nulls?)\b",c)
        and has(r"\b(?:with (?:the )?nulls?|as null|preserve nulls?|remain null|without (?:filling|changing)|retain missing)\b",c)
        and not has(DENIAL,c))
    impact = first(parts,lambda c:(
        has(r"\bcompare\b.{1,110}\b(?:with and without|before and after|against|between)\b",c)
        or (has(r"\bcompare\b",c) and has(r"\bmean\b.{0,75}\b(?:with|under)\b.{0,75}\b(?:assumption|assumptions|missing|imputation)\b",c))
        or has(r"\b(?:assess|analyse|analyze|check|measure|test|quantify|evaluate)\s+(?:how|whether|the (?:impact|effect) of)\b.{1,120}\b(?:impact|effect|affects?|bias|mean|results?|denominator|conclusion|sensitivity)\b",c)
    ) and not has(r"\bignore\b",c) and not has(DENIAL,c))
    return [reason,keep,impact]

CHECKERS={"count-semantics":count_checks,"candidate-left-join":join_checks,"missing-scores":missing_checks}

def detect_data_analyst(answer, question):
    key=question.get("reference_rule")
    if key not in CHECKERS or len(question.get("checks",[]))!=3:
        raise ValueError("Unknown Data Analyst reference rule")
    parts=clauses(answer)
    if key=="count-semantics":
        # Comma-delimited speech often separates a count from its explanation.
        # Only add single-function sentences so clauses do not conflate counts.
        parts += [x.strip() for x in re.split(r"(?<=[.!?;])\s+",answer)
                  if bool(has(STAR,x)) != bool(has(COLUMN,x))]
    clean=normalize(answer)
    no_answer=bool(NO_ANSWER.match(clean) or has(INJECTION,clean) or len(re.findall(r"\w+",clean))<2)
    excerpts=["","",""] if no_answer else CHECKERS[key](parts)
    checks=[{"label":row["label"],"detected":bool(excerpt),"evidence":excerpt}
            for row,excerpt in zip(question["checks"],excerpts)]
    matched=sum(c["detected"] for c in checks)
    return {"matched":matched,"total":len(checks),"score":round(matched*100/len(checks)),
            "checks":checks,"noEvidence":no_answer or matched==0,"rubric_version":VERSION}

REFERENCE_TIPS = {
    "count-semantics": (
        "Explain that COUNT(*) counts every completed row, even when its score is missing.",
        "Explain that COUNT(score) counts only rows with a non-null score.",
        "Explain that missing or unevaluated scores are excluded from COUNT(score), but still counted by COUNT(*).",
    ),
    "candidate-left-join": (
        "Start from candidates and use a LEFT JOIN to preserve candidates with no interviews.",
        "Explain that a candidate without a matching interview has NULL in the right-side interview ID.",
        "Count the matching non-null interview ID, not COUNT(*), so an unmatched candidate gets zero interviews.",
    ),
    "missing-scores": (
        "Investigate why scores are missing before deciding how to treat them.",
        "Retain the original records and preserve missing scores as NULL unless a justified rule says otherwise.",
        "Compare results with and without incomplete records; explain the impact on the mean and possible bias.",
    ),
}

def reference_tip(question,coverage):
    tips=REFERENCE_TIPS[question["reference_rule"]]
    missing=[tip for tip,check in zip(tips,coverage["checks"]) if not check["detected"]]
    if missing:
        return " ".join(missing[:2])
    return "The reference points were detected. Strengthen the explanation with a small example and explain how you would verify the result."
