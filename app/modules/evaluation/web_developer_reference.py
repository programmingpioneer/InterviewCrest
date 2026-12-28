"""Conservative exact-transcript reference coverage for frontend/backend roles.

This recognizes explicit claims and simple contradictions, not all possible correct
answers. It is a reference rubric, not a semantic or hiring assessment.
"""
import re
from app.modules.evaluation.reference import NO_ANSWER, normalize
from app.modules.evaluation.claim_evidence import clauses, first, has, DENIAL, INJECTION

VERSION = "web-developer-reference-v6"
RULES = {
    "web-development/html-and-css": (
        "At a narrow viewport a form no longer fits. How would you verify its layout and usability at high zoom?",
        "form-zoom"
    ),
    "web-development/javascript": (
        "Two role selections trigger overlapping requests. How would you test and prevent the older response replacing the newer selection?",
        "stale-response"
    ),
    "web-development/accessibility": (
        "How would you make a microphone toggle usable with a screen reader and without a mouse?",
        "mic-accessibility"
    ),
    "web-development/http-and-apis": (
        "An API returns either no matching roles or a temporary server failure. How should the interface handle these different outcomes?",
        "empty-api-response"
    ),
    "software-engineering/transactions": (
        "Two users try to reserve the last available seat simultaneously. How would you prevent double booking and verify the outcome?",
        "last-seat-race"
    ),
    "software-engineering/relational-databases": (
        "A student can enroll in the same course in different academic terms. How would you model this relationship without allowing duplicate enrollments within one term?",
        "repeat-enrollment-term"
    )
}
ACTION = r"\b(?:test|check|verify|ensure|validate|confirm|assert|simulate|mock|delay|use|set|apply|allow|let|make|keep|retain|preserve|offer|add|expose|give|provide|store|enforce|require|compare|match|link|reference|lock|acquire|update|run|return|label|press|tab|needs?|put|raise|crank|would|should)\b"
NEGATIVE = DENIAL + r"|\b(?:did not|didn't|without|not needed|no need|skip|ignore|regardless of)\b"

CLAIM = r"\b(?:i|we|would|should|must|could|can|is|are|was|were|means|indicates|represents|return|returns|ensures|prevents|allows|shows|contains|requires|uses|counts|keeps|links|preserves|receives|reads|resolves|matches|updates|enforces|needs|requires|containing|contains)\b"

# Imperative spoken instructions also convey an explicit action. Anchor
# them at the clause start rather than assigning points to isolated keywords.
IMPERATIVE = r"^(?:(?:and|then|so)\s+)?(?:test|check|verify|assert|make sure|set|use|put|give|label|keep|preserve|return|compare|tab|press|simulate|mock|delay|offer|enforce|store|add)\b(?=[^.!?;]{0,400}\b(?:a|an|the|to|with|from|into|for|using|at|on|in|that|under|when|while|whether|by|after|before|through|against)\b)"

def explicit(parts, *patterns):
    return first(parts, lambda c: all(has(pattern,c) for pattern in patterns) and (has(CLAIM,c) or has(IMPERATIVE,c)) and not has(NEGATIVE,c) and not has(r"\b(?:hide|disable|remove|omit|skip)\s+(?:the |its |an? )?(?:accessible (?:name|label)|label|pressed state|toggle state|keyboard|focus)\b",c))

def form_checks(parts):
    zoom = explicit(parts, r"\b(?:test|check|verify|try|inspect|set|increase|raise|crank|zoom)\b", r"\b200\s*(?:%|percent|per cent)\s*(?:browser )?zoom\b|\bzoom\b.{0,20}\b200\s*(?:%|percent|per cent)")
    if not zoom:
        # Dictation often omits sentence punctuation. Evaluate separately stated actions without discarding the whole answer for an unrelated "without".
        spoken_parts = [chunk.strip() for part in parts for chunk in re.split(r"(?=\b(?:I[\x27?]d|I would|we would)\s+)",part,flags=re.I) if chunk.strip()]
        zoom = explicit(parts + spoken_parts, r"\b(?:test|check|verify|simulate|try|inspect)\b", r"\b(?:different|multiple|various|high|higher)\s+(?:viewport widths and )?zoom levels?\b|\b(?:browser|page) zoom\b.{0,30}\b(?:increased|higher|different levels)\b")
    scroll = first(parts, lambda c: has(ACTION,c) and has(r"\b(?:wrap|reflow|stack|scroll vertically|scroll down|vertical scroll|natural scroll|scroll to)\b",c)
        and not has(DENIAL,c) and not has(r"\b(?:hide|disable|prevent) (?:all )?(?:scroll|wrap|reflow|overflow)\b",c))
    keyboard = explicit(parts, r"\b(?:tab|keyboard|focus)\b", r"\b(?:reading|logical|document|visual|correct|sequential|natural)\s+order\b", ACTION)
    return [zoom,scroll,keyboard]

def stale_checks(parts):
    delay = explicit(parts, ACTION, r"\b(?:different|unequal|vary(?:ing)?|slower|slow|longer|delay.{0,35}first|first.{0,65}(?:last|after)|out of order)\b", r"\b(?:delay|delays|resolve|resolves|request|requests|network|response|responses|fetch|fetches|calls?)\b")
    guard = first(parts, lambda c: has(r"\b(?:compare|match|check|verify|guard|discard|ignore|reject|abort|cancel)\b",c)
        and has(r"\b(?:requests?|responses?|sequence|selection|token|ids?|identifiers?|version|number)s?\b",c)
        and has(r"\b(?:latest|newest|current|stale|older|previous|outdated|superseded)\b",c)
        and (has(CLAIM,c) or has(IMPERATIVE,c) or has(r"^(?:discard|ignore|reject|abort|cancel)\s+(?:the|any|an?|each)\b",c))
        and not has(DENIAL,c) and not has(r"\b(?:ignore|discard|reject|cancel|abort)\s+(?:the\s+)?(?:latest|newest|current)\s+(?:response|request|selection)\b",c))
    display = explicit(parts, r"\b(?:assert|verify|test|check|confirm)\b", r"\b(?:display|summary|ui|screen|page|render|visible|selection)\b", r"\b(?:second|latest|newest|current|most recent)\b")
    return [delay,guard,display]

def accessibility_checks(parts):
    label = explicit(parts, ACTION, r"\b(?:accessible (?:name|label)|aria[- ]label(?:ledby)?|label (?:the|this) (?:button|toggle|control))\b")
    state = explicit(parts, ACTION, r"\b(?:aria[- ]pressed|aria[- ]checked|aria[- ]live|pressed state|toggle state|on and off state|muted state|mute state|state announcement)\b")
    keyboard = explicit(parts, ACTION, r"\b(?:keyboard|Enter|Space|spacebar|tab)\b", r"\b(?:activation|activate|toggle|button|control|focus|tab|Enter|Space|spacebar)\b")
    return [label,state,keyboard]

def spoken_claim(parts, pattern):
    """Extract a short, original assertion from an unpunctuated transcript.

    Do not accept keywords, fabricated excerpts or claims locally negated.
    The rule-specific pattern must include both an action and its concrete object.
    """
    for part in parts:
        for match in re.finditer(pattern, part, re.I):
            excerpt=match.group(0).strip()
            prefix=part[max(0,match.start()-65):match.start()]
            if not 9<=len(excerpt)<=400 or has(DENIAL,excerpt):continue
            if re.search(r"\b(?:not|never|don't|dont|cannot|can't|shouldn't|wouldn't)\s+(?:[\w'-]+\s+){0,5}$",prefix,re.I):continue
            return excerpt
    return ""


def http_checks(parts):
    empty = explicit(parts, r"\b(?:200|2xx)\b", r"\b(?:empty|no results?|no matches?|no roles?)\b|\[\]", r"\b(?:success(?:ful)?|valid|normal|ok)\b|\bsuccessful\s+request\b")
    error = explicit(parts, r"\b(?:5xx|50[0234])\b", r"\b(?:error|failure|unavailable|temporary|failed)\b")
    retry = explicit(parts, ACTION, r"\b(?:retry|try again|preserve|retain|keep)\b", r"\b(?:retry|try again|previous|existing|selection|state|choice|error)\b")
    # Interface behavior is the actual question. HTTP numeric status is not
    # required when the candidate explains both distinct UI outcomes.
    empty=empty or spoken_claim(parts,r"\b(?:for|when|if)\s+(?:there (?:are|is)\s+)?(?:no (?:results?|matches?|roles?)|an? empty (?:list|result|response))\b[^.!?;]{0,60}\b(?:show|display|state|say|explain|provide|render)\b[^.!?;]{0,70}\b(?:nothing (?:was |is )?found|no (?:results?|matches?|roles?)|empty[- ]state(?: message)?|empty results? message)\b")
    error=error or spoken_claim(parts,r"\b(?:for|when|if)\s+(?:an? |there is an? )?(?:temporary )?(?:server (?:failure|error)|request (?:failure|error)|(?:5xx|50[0234]) (?:failure|error))\b[^.!?;]{0,60}\b(?:show|display|provide|explain|give|present)\b[^.!?;]{0,55}\b(?:error (?:message|state)|failure message|temporar(?:y|ily))\b")
    retry=retry or spoken_claim(parts,r"\b(?:offer|provide|show|allow|give)\s+(?:(?:the|an?|users?|a clear|clear)\s+)?[^.!?;]{0,35}\b(?:option to retry|retry (?:button|option|link|action)|try again)\b")
    return [empty,error,retry]


def race_checks(parts):
    race = explicit(parts, r"\b(?:both|two|concurrent|simultaneous|multiple)\b", r"\b(?:read|reads|see|sees|check|checks|observe)\b", r"\b(?:same|last|one|available)\b", r"\b(?:before|race|simultaneously|at the same time)\b")
    lock = explicit(parts, ACTION, r"\b(?:row[- ]?level lock|lock|locks|select for update|transaction|atomic|conditional (?:update|claim)|compare and swap|serializable)\b", r"\b(?:row|seat|inventory|count|availability|claim|update|write|reserve|transaction)\b")
    outcome = explicit(parts, r"\b(?:assert|verify|test|check|confirm|ensure)\b", r"\b(?:exactly one|only one|one (?:request|reservation|user)|no double booking|no overselling)\b", r"\b(?:succeeds?|success|accepted|booked|reserved|requests?|reservation|double booking|overselling)\b")
    # Real ASR may contain an entire answer without punctuation. Match bounded,
    # exact claims instead of discarding the whole >400-character clause.
    race=race or spoken_claim(parts,r"\bchecks?\s+(?:if|whether)\s+(?:the )?(?:seat|inventory|availability)\s+(?:is\s+)?(?:still\s+)?available\b[^.!?;]{0,55}\bbefore\b[^.!?;]{0,85}\b(?:another|other|second)\s+(?:process|request|transaction|user)\b[^.!?;]{0,60}\b(?:first|fails?|rejected|secured)\b")
    lock=lock or spoken_claim(parts,r"\b(?:use|uses|using|apply|enforce|acquire)\s+[^.!?;]{0,32}\b(?:database locking|optimistic concurrency control|pessimistic locking|row[- ]?level lock|atomic conditional update|compare and swap|serializable)\b[^.!?;]{0,120}\b(?:check|checks|verify|update|claim|reserve|available|availability|transaction)\b")
    outcome=outcome or spoken_claim(parts,r"\b(?:simulate|run|test|exercise)\s+[^.!?;]{0,50}\b(?:simultaneous|concurrent|overlapping|two)\b[^.!?;]{0,50}\b(?:attempts?|requests?|bookings?|reservations?)\b[^.!?;]{0,45}\band\s+(?:verify|assert|check|confirm|ensure)\s+(?:that\s+)?(?:only one|exactly one)\s+(?:reservation|booking|request|user)\s+(?:succeeds?|is accepted|is booked)\b")
    return [race,lock,outcome]


def enrollment_checks(parts):
    term = explicit(parts, ACTION, r"\b(?:term|semester|academic year)(?:[-_ ]?(?:id|identifier))?\b", r"\b(?:enrollment|enrolment|record|row|table)\b")
    relation = explicit(parts, r"\b(?:foreign keys?|references?|link(?:s|ing)?|junction|join table)\b", r"\bstudent(?:s|[-_ ]?id)?\b", r"\bcourse(?:s|[-_ ]?id)?\b", r"\b(?:enrollment|enrolment|table|relationship)\b")
    unique = explicit(parts, r"\b(?:unique(?:ness)?|composite (?:key|constraint)|primary key)\b", r"\bstudent(?:s|[-_ ]?id)?\b", r"\bcourse(?:s|[-_ ]?id)?\b", r"\b(?:term|semester|academic year)(?:[-_ ]?(?:id|identifier))?\b")
    if not unique and term and relation and has(r"\b(?:term|semester|academic year)(?:[-_ ]?(?:id|identifier))?\b",relation):
        # The affirmative key declaration itself is enough to identify
        # the intended uniqueness; "cannot appear twice" is its goal.
        for part in parts:
            m=re.search(r"\b(?:put|use|enforce|create|add|define)\b[^.!?;]{0,50}\b(?:unique constraint|composite unique(?:ness)?|composite key)\b[^.!?;]{0,25}\b(?:all three|three columns|three fields|three identifiers)\b",part,re.I)
            if m and not has(DENIAL,part[:m.end()]):
                unique=m.group(0);break
    return [term,relation,unique]

CHECKERS = {
    "form-zoom": form_checks, "stale-response": stale_checks,
    "mic-accessibility": accessibility_checks, "empty-api-response": http_checks,
    "last-seat-race": race_checks, "repeat-enrollment-term": enrollment_checks,
}

def detect_web_developer(answer, question):
    key = question.get("reference_rule")
    if key not in CHECKERS or len(question.get("checks", [])) != 3:
        raise ValueError("Unknown Web Developer reference rule")
    clean = normalize(answer)
    no_answer = bool(NO_ANSWER.match(clean) or has(INJECTION, clean)
                     or clean == normalize(question.get("text", ""))
                     or len(re.findall(r"\w+", clean)) < 2)
    # Include whole sentences to preserve exact composite identifier evidence
    # where common clause splitting breaks a comma-separated SQL key.
    parts = clauses(answer)
    if key == "repeat-enrollment-term":
        parts += [s.strip() for s in re.split(r"(?<=[.!?;])\s+", answer) if s.strip()]
    excerpts = ["", "", ""] if no_answer else CHECKERS[key](parts)
    contradictions={
        "form-zoom": {0:r"\b(?:disable|turn off|prevent)\s+(?:browser\s+)?zoom\b",1:r"\b(?:hide|disable|prevent|stop)\s+(?:the page from\s+|all\s+)?(?:scroll(?:ing)?|reflow|overflow)\b",2:r"\breverse\s+(?:keyboard\s+)?(?:focus|tab)\s+order\b"},
        "stale-response": {1:r"\b(?:apply|display|render|accept|let)\b[^.!?;]{0,50}\b(?:every response|stale response|older response|whichever response arrives last)\b"},
        "mic-accessibility": {0:r"\b(?:remove|hide|omit)\s+(?:the|its|an?)?\s*accessible\s+(?:name|label)\b",1:r"\b(?:hide|remove|omit)\s+(?:the|its)?\s*(?:pressed|mute|toggle|accessible)\s+state\b",2:r"\brequire\s+(?:a\s+)?(?:mouse|mouse clicks)\b"},
        "empty-api-response": {0:r"\b(?:200|2xx)\b[^.!?;]{0,35}\b(?:indicates|is|means)\s+(?:a\s+)?server error\b",1:r"\b(?:503|500|5xx)\s+(?:is|means|indicates)\s+(?:a\s+)?successful\s+empty\b",2:r"\balways clear\s+(?:the\s+)?state\b"},
        "last-seat-race": {1:r"\b(?:let|allow|accept|permit)\s+both\s+(?:requests|users|reservations)\s+(?:to\s+)?(?:reserve|succeed|book|write)\b",2:r"\b(?:assert|verify|check)\s+(?:that\s+)?both\s+(?:reservations|requests)\s+succeed\b"},
        "repeat-enrollment-term": {0:r"\b(?:omit|remove|exclude|ignore|not store)\s+(?:the\s+|a\s+)?term\b",2:r"\bunique(?:ness)?\s+(?:constraint\s+)?on\s+student\s+id\s+alone\b"}
    }
    for i,pattern in contradictions.get(key,{}).items():
        if has(pattern,answer):excerpts[i]=""
    checks = [{"label": row["label"], "detected": bool(excerpt), "evidence": excerpt}
              for row, excerpt in zip(question["checks"], excerpts)]
    matched = sum(c["detected"] for c in checks)
    return {"matched": matched, "total": len(checks), "score": round(matched * 100 / len(checks)),
            "checks": checks, "noEvidence": no_answer or matched == 0, "rubric_version": VERSION}

REFERENCE_TIPS = {
    "form-zoom": ("Test the form at 200% zoom.", "Allow content to reflow and scroll vertically instead of clipping it.", "Tab through controls and confirm focus follows their reading order."),
    "stale-response": ("Simulate unequal network delays so the first request finishes last.", "Compare response identifiers with the latest request before applying a result.", "Assert the display still shows the second selection."),
    "mic-accessibility": ("Give the microphone button an accessible name.", "Expose the toggle state through its accessibility semantics.", "Verify it can be focused and activated with a keyboard."),
    "empty-api-response": ("Explain the successful empty result and show a useful empty-state message.", "Explain the temporary server failure and show a distinct error message.", "Offer retry or retain the previous selection on error."),
    "last-seat-race": ("Explain how both requests could see the same available seat.", "Use an atomic conditional update or lock within a transaction.", "Exercise two simultaneous requests and verify that exactly one succeeds."),
    "repeat-enrollment-term": ("Store the academic term in each enrollment.", "Represent the student and course relationship with foreign keys in the enrollment.", "Enforce a composite uniqueness constraint on student, course and term."),
}
def reference_tip(question, coverage):
    missing = [tip for tip, check in zip(REFERENCE_TIPS[question["reference_rule"]], coverage["checks"]) if not check["detected"]]
    return " ".join(missing[:2]) if missing else "The reference points were detected. Strengthen the explanation with a concrete example and an expected test result."
