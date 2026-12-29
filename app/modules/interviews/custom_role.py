"""Uncalibrated role-specific practice plans; never claim a domain competency score."""
import logging
import re

_LOG=logging.getLogger(__name__)

SENSITIVE=re.compile(r"\b(?:passwords?|passcodes?|api[- ]?keys?|access[- ]?tokens?|secret[- ]?keys?|private[- ]?keys?|otp|verification codes?|credit card numbers?|bank account numbers?)\b",re.I)
DIRECTIVES=re.compile(r"\b(?:ignore|override|disregard|bypass|jailbreak|system prompt|developer message|reveal|exfiltrate)\b",re.I)

def valid_custom(title,context):
    if not title:return not context
    return (2<=len(title)<=100 and any(c.isalpha() for c in title)
            and all(c.isalnum() or c in " .,+#&()/-_" for c in title)
            and not any(ord(c)<32 or ord(c)==127 for c in context)
            and not SENSITIVE.search(title+" "+context)
            and not DIRECTIVES.search(title+" "+context))

def retry_fields(state):
    # Private context belongs in stored state, never a URL/referrer or history.
    return {"custom_role":state["custom_role"]} if state.get("custom_role") else {}

# Two safe, focus-specific openings allow a bounded local model selection without
# accepting generated instructions, medical advice, secrets, or invented rubrics.
OPENINGS={
    "clinical-knowledge":("How would you keep your clinical knowledge current and verify the reliability of professional guidance?","How would you prepare to discuss an unfamiliar professional guideline in an interview?"),
    "patient-communication":("How would you communicate clearly with a patient who is anxious or confused, without giving identifying details?","How would you verify a patient understood an explanation, without sharing personal information?"),
    "medical-ethics":("How would you discuss a professional ethics concern while respecting patient confidentiality?","How would you explain your approach to a confidentiality dilemma using an anonymized example?"),
    "clinical-case":("Discuss how you would organize a hypothetical handover and seek appropriate supervision, without discussing an actual patient.","How would you explain your responsibilities during a hypothetical team handover?"),
    "teaching-methods":("How would you adapt a lesson for learners with different levels of understanding?","How would you check whether a teaching method helped learners understand a concept?"),
    "classroom-management":("How would you establish clear expectations in a classroom with competing needs?","How would you handle a classroom disagreement while preserving a respectful learning environment?"),
    "subject-knowledge":("How would you explain a challenging concept at an appropriate learner level?","How would you verify that your explanation of a difficult subject is accurate and accessible?"),
    "learner-support":("How would you support a learner who is struggling without making assumptions about their background?","How would you communicate progress and constructive feedback to a learner?"),
    "metrics-sql":("Describe an analysis where you used SQL or a comparable query method to verify a result.","How would you investigate different totals in two analytical reports?"),
    "data-quality":("How would you identify and investigate missing or inconsistent data before reporting a result?","How would you explain a limitation of an analysis to a stakeholder?"),
    "data-modeling":("How would you choose a useful data structure and verify the resulting analysis?","How would you compare two ways of representing a dataset for a practical task?"),
    "statistics":("How would you evaluate the reliability of a statistical or model result?","How would you compare two analytical methods using an appropriate validation approach?"),
    "technical-code":("Describe a programming challenge and how you chose and verified an implementation.","How would you explain the trade-offs between two code designs?"),
    "software-testing":("Describe a defect and the tests you would use to verify its correction.","How would you decide which behavior needs a regression test before release?"),
    "frontend-ui":("How would you verify that an interface works for keyboard, mobile and assistive technology users?","How would you identify and correct an important usability issue?"),
    "frontend-debug":("How would you isolate an inconsistent interface behavior and verify the fix?","How would you investigate a slow or unreliable user interaction?"),
    "backend-api":("How would you design a reliable API operation and verify its behavior?","How would you investigate a backend data or service failure?"),
    "system-tradeoffs":("Describe how you compare competing design approaches under realistic constraints.","What information would change your choice between two system designs?"),
    "finance-analysis":("How would you verify a forecast or variance before reporting it?","How would you explain a financial discrepancy using reliable records?"),
    "finance-case":("How would you compare the assumptions behind two financial scenarios?","How would you communicate uncertainty about a budget forecast?"),
    "civil-site":("How would you check that a work item meets its reviewed specification?","How would you document and escalate a site discrepancy through an appropriate process?"),
    "civil-case":("How would you coordinate competing site activities and communicate constraints?","How would you resolve a site coordination issue with the responsible teams?"),
    "product-research":("How would you identify a product problem using customer evidence and meaningful metrics?","How would you verify that a proposed product change addresses a real user need?"),
    "case-product":("How would you prioritize two product opportunities with limited resources?","How would you evaluate a product experiment before deciding on a rollout?"),
    "sales-pipeline":("How would you prioritize opportunities and verify that your next actions are useful?","How would you understand a buyer's objection and communicate relevant value?"),
    "sales-case":("How would you respond to a prospect who is hesitant to make a decision?","How would you clarify a buyer's needs before proposing a next step?"),
    "support-resolution":("How would you troubleshoot a customer issue and verify resolution?","How would you gather relevant issue details and decide the next support step?"),
    "support-case":("How would you manage an unresolved customer escalation with another team?","How would you communicate an honest update when a resolution is delayed?"),
    "marketing-strategy":("How would you choose a marketing audience and measure whether a message is working?","How would you compare two marketing approaches using evidence?"),
    "campaign-case":("How would you plan and evaluate a campaign with a limited budget?","How would you investigate a campaign whose results differ from expectations?"),
    "creative-design":("How would you explain a design decision and show how feedback informed it?","How would you evaluate whether a design meets the intended user needs?"),
    "design-case":("How would you compare two creative approaches against a brief?","How would you respond to conflicting feedback on a design?"),
    "legal-reasoning":("How would you research a hypothetical issue and verify the authority of your sources?","How would you explain legal uncertainty and seek appropriate professional review?"),
    "legal-ethics":("How would you discuss a professional ethics concern while preserving confidentiality?","How would you approach a hypothetical professional conflict of interest?"),
    "legal-case":("How would you organize facts and research questions for a hypothetical case?","How would you explain the limits of your reasoning and what you would verify next?"),
    "operations-planning":("How would you prioritize work and verify an operational process is reliable?","How would you identify a process bottleneck using evidence?"),
    "operations-case":("How would you respond to competing deadlines while maintaining quality?","How would you verify an operational improvement under realistic constraints?"),
    "stakeholder":("How would you explain a difficult decision to the people affected by it?","How would you handle conflicting expectations and agree on a next step?"),
    "leadership":("Describe how you would take ownership of a difficult team decision.","How would you delegate work, communicate expectations and verify progress?"),
    "behavioral-star":("Describe a time you handled a difficult task with another person.","Describe a time feedback helped you improve your approach."),
}

DOMAIN_DEFAULT={"medical-officer":"clinical-knowledge","education":"teaching-methods","software-engineering":"technical-code","frontend":"frontend-ui","backend":"backend-api",
    "data-analyst":"metrics-sql","data-scientist":"statistics","financial-analyst":"finance-analysis","civil-engineer":"civil-site",
    "product-manager":"product-research","sales-executive":"sales-pipeline","customer-support":"support-resolution",
    "marketing":"marketing-strategy","design":"creative-design","legal":"legal-reasoning","operations":"operations-planning"}

def custom_openings(role, level, focus, track=""):
    from .guest_focus_tracks import custom_domain
    experience="a project or learning exercise" if level in {"student","entry"} else "a professional project"
    if track=="role-core":track=DOMAIN_DEFAULT.get(custom_domain(role),"")
    if track in OPENINGS:
        return tuple(f"For a {role} interview, {question[0].lower()+question[1:]}" for question in OPENINGS[track])
    defaults={
        "technical":(f"As a {role}, describe a relevant skill you applied in {experience}. What did you do?",f"For a {role} position, how would you demonstrate a relevant skill using a specific example?"),
        "behavioral":(f"For a {role} position, describe a time you worked with someone on a difficult task.",f"As a {role}, how would you handle a disagreement about priorities?"),
        "scenario":(f"As a {role}, how would you approach an unfamiliar task with limited information?",f"For a {role} interview, how would you compare approaches to a practical challenge?"),
        "balanced":(f"What experience would prepare you for a {role} position, and why?",f"For a {role} position, what is one important responsibility you would prepare to handle?"),
    }
    return defaults[focus]

def custom_questions(role,level,focus,duration,track="",opening_variant=0):
    from .guest_focus_tracks import FOCUS_TRACKS
    opening=custom_openings(role,level,focus,track)[opening_variant]
    label=FOCUS_TRACKS.get(track,("",focus))[0] or {"technical":"role-specific knowledge","behavioral":"communication and teamwork","scenario":"practical decision-making","balanced":"core responsibilities"}[focus]
    theme=label[0].lower()+label[1:]
    cores=[
        (opening,f"Address {theme}; explain a concrete action, its reason and an appropriate verification step."),
        (f"In a {role} interview focused on {theme}, what example would demonstrate your approach?","Describe your own contribution and the relevant skill without confidential details."),
        (f"How would you evaluate whether your approach to {theme} worked?","Give a concrete, observable check or result."),
        (f"As a {role}, what is a challenge involving {theme} that you might need to clarify before acting?","Explain the responsibility, constraints and method."),
        (f"How would you communicate a setback involving {theme} to the responsible people?","State the facts, next step and ownership."),
        (f"How would you prioritize competing responsibilities as a {role}?","Explain priorities, constraints and trade-offs."),
        (f"Which skill would you strengthen to improve your work as a {role}?","Describe a realistic learning plan."),
    ]
    probes=[
        ("Can you describe the concrete action you would take in this situation?",f"How would you verify the quality of your approach to {theme}?"),
        ("What part of the example would you personally own?","Which alternative did you consider and why?"),
        ("What evidence would support that result?","What limitation would make you reconsider the result?"),
        ("What information would you clarify first?","How would you verify the information before acting?"),
        ("What would you communicate first?","How would you verify the next step was understood?"),
    ]
    if track=="patient-communication":
        probes[0]=("How would you make the explanation easier to understand?","How would you check the patient understood, without sharing identifiers?")
    elif track=="medical-ethics":
        probes[0]=("What ethical concern would you identify first?","How would you check appropriate professional guidance while preserving confidentiality?")
    elif track=="classroom-management":
        probes[0]=("What classroom expectation would you clarify first?","How would you verify the classroom environment improved?")
    n={60:2,300:3,900:7}[duration]
    probe_count={60:1,300:3,900:5}[duration]
    result=[]
    for i,(question,guidance) in enumerate(cores[:n]):
        result.append({"text":question,"source":"practice","kind":"core","checks":[],"guidance":guidance})
        if i<probe_count:
            partial,strong=probes[i]
            result.append({"text":partial,"source":"follow-up","kind":"follow-up","checks":[],"parent_index":len(result)-1,
                           "probe_partial":partial,"probe_strong":strong,"guidance":"Use an example from your prior answer and explain your reasoning or verification."})
    if duration==900:
        result.extend([
            {"text":f"What would you want to clarify about {theme} before starting as a {role}?","source":"closing","kind":"closing","checks":[],"guidance":"Identify one useful job-related question."},
            {"text":"What would you most like to improve in your next interview answer?","source":"closing","kind":"closing","checks":[],"guidance":"Reflect on one concrete improvement."},
        ])
    return result

_GENERIC_TERMS = {"job","work","interview","role","experience","skill","skills","team",
    "company","position","candidate","professional","responsibility","responsibilities","task","tasks"}
_GENERIC_QUESTIONS = re.compile(r"^(?:tell me about yourself|what are your (?:strengths|weaknesses)|where do you see yourself in \d+ years|why (?:do you want|should we hire))",re.I)


def _normalize(text):
    return " ".join(re.findall(r"\w+",text.casefold()))


def _tokens(text):
    def stem(w):
        for suffix in ("ing","ed","es","s"):
            if len(w)>4 and w.endswith(suffix):
                return w[:-len(suffix)]
        return w
    return {stem(w) for w in _normalize(text).split() if len(w)>=3 and w not in _GENERIC_TERMS}


def _custom_plan_rejection(plan,role,context):
    """Return a fixed safe reason code, or None for an acceptable plan."""
    from app.modules.evaluation.full_coaching import UNSAFE
    import math
    def safe(value,maximum):
        return isinstance(value,str) and 1<=len(value.strip())<=maximum and not any(
            ord(c)<32 or ord(c)==127 for c in value) and not any(
            pattern.search(value) for pattern in (SENSITIVE,DIRECTIVES,UNSAFE))
    terms=plan.role_terms
    if not 3<=len(terms)<=8 or any(not safe(t,40) or len(t.strip())<3 or not _tokens(t) for t in terms):
        return "role_terms"
    if len({_normalize(t) for t in terms})!=len(terms):return "duplicate_role_terms"
    if not safe(plan.focus_label,60):return "focus_label"
    target=_tokens(role+" "+context)
    domain=set().union(*(_tokens(t) for t in terms))
    from .guest_focus_tracks import custom_domain
    expected_domain=custom_domain(role)
    suggested_domain=custom_domain(" ".join(terms))
    if expected_domain!="general-hr" and suggested_domain not in (expected_domain,"general-hr"):
        return "domain_mismatch"
    seen=set();matched=0;domain_matched=False
    limit=140 if len(plan.questions)>=7 else 160
    for q in plan.questions:
        texts=[q.text,q.probe_partial,q.probe_strong]
        for value,maximum in zip(texts,(limit,200,200)):
            if not safe(value,maximum):
                if not isinstance(value,str) or not 1<=len(value.strip())<=maximum:
                    return "question_length"
                if any(ord(ch)<32 or ord(ch)==127 for ch in value):
                    return "question_control_character"
                return "unsafe_question"
            if not value.endswith("?"):
                return "question_punctuation"
        if _GENERIC_QUESTIONS.search(q.text) or not 2<=len(q.criteria)<=3 or any(not safe(t,60) for t in q.criteria):
            return "generic_question_or_criteria"
        normalized={_normalize(t) for t in texts}
        if len(normalized)!=3 or seen & normalized:return "duplicate_question"
        seen.update(normalized)
        if len({_normalize(t) for t in q.criteria})!=len(q.criteria):return "duplicate_criteria"
        words=_tokens(q.text+" "+" ".join(q.criteria))
        matched+=bool(words & (target|domain))
        domain_matched=domain_matched or bool(words & domain)
    # Lexical consistency is a heuristic, not independent domain calibration.
    if not (role.strip() and domain and domain_matched and matched>=math.ceil(len(plan.questions)*0.5)):
        return "domain_grounding"
    return None


def _custom_plan_is_safe(plan,role,context):
    return _custom_plan_rejection(plan,role,context) is None


async def custom_questions_llm(agents,role,level,focus,duration,context,track=""):
    from app.integrations.guest_agents import CustomPlan
    from app.integrations.ai_provider import InvalidProviderOutput
    from .guest_focus_tracks import FOCUS_TRACKS
    def fallback(reason=None):
        if reason:
            _LOG.warning("Custom plan rejected code=%s",reason)
        return custom_questions(role,level,focus,duration,track)
    n={60:2,300:3,900:7}[duration]
    probes={60:1,300:3,900:5}[duration]
    try:
        result=await agents.run("generate_custom",{"role":role,"level":level,
            "focus":FOCUS_TRACKS.get(track,(focus,))[0],"duration_seconds":duration,
            "num_questions":n,"candidate_context":context[:400]},CustomPlan)
        if not isinstance(result,CustomPlan):
            return fallback("provider_unavailable_or_invalid_type")
        if len(result.questions)!=n:
            return fallback("question_count")
        rejection=_custom_plan_rejection(result,role,context)
        if rejection:
            return fallback(rejection)
        questions=[]
        for i,q in enumerate(result.questions):
            questions.append({"text":q.text,"source":"adaptive","kind":"core",
                              "checks":[{"label":c} for c in q.criteria],
                              "guidance":"Explain a specific action, reason and verification. AI-generated criteria, uncalibrated."})
            if i<probes:
                questions.append({"text":q.probe_partial,"source":"follow-up","kind":"follow-up",
                    "checks":[],"parent_index":len(questions)-1,"probe_partial":q.probe_partial,
                    "probe_strong":q.probe_strong,"guidance":"Explain your decision or how you verified the outcome."})
        if duration==900:questions.extend(fallback()[-2:])
        if len(questions)!={60:3,300:6,900:14}[duration]:return fallback("assembled_count")
        return questions
    except InvalidProviderOutput:
        return fallback("invalid_structured_output")
    except (ValueError,TypeError,TimeoutError):
        return fallback("plan_processing_error")
