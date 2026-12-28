"""Editorial practice material and supported guest interview options."""
from app.modules.evaluation.reference import rubrics
from app.modules.interviews.router import GENERAL_LESSONS, ROLE_LESSONS

from app.modules.interviews.editorial import EDITORIAL

# Original article references, with substantive local study content and matching prompts.
ARTICLE_GUIDES = {
    "common-mistakes": ("Interview Essentials", "essentials", "Answer Skills",
        "How would you replace a vague claim with a direct answer and a verified result?",
        ("Answer the question before adding supporting details.", "Use a concrete action you personally took.",
         "Give one specific example and explain how you checked the result.",
         "If you are unsure, clarify the question and describe the next verification."),
        "A direct, checkable answer is stronger than a long unsupported claim."),
    "clear-wording": ("Interview Essentials", "essentials", "Communication",
        "Replace 'I helped the team' with your own action, concrete detail and checked outcome.",
        ("Start with a specific action verb.", "Name the task or object you personally worked on.",
         "Separate your role from the team's result.", "Only report measurements you actually have."),
        "Replace generic words with a clear action and an observable result."),
    "improve-your-answer": ("Interview Essentials", "essentials", "Practice Method",
        "Pick a missing reference point, revise your answer and explain how you would verify improvement.",
        ("Read one piece of feedback and choose a single missing point.", "Revise your answer in your own words with a concrete example.",
         "Practise the same question aloud, then compare attempts.", "Check the target criterion and choose your next step."),
        "Compare like-for-like practice rather than unrelated scores."),
    "star": ("Behavioral & Leadership", "behavioral", "Core Framework",
        "Explain a decision you made under time pressure. What trade-offs did you accept?",
        ("Situation: briefly describe the problem and constraints.",
         "Task: state what you owned and the intended outcome.",
         "Action: explain alternatives, your decision and why.",
         "Result: state what you verified and what you would improve."),
        "Use real measurements when available; otherwise describe the verification honestly."),
    "conflict": ("Behavioral & Leadership", "behavioral", "Teamwork",
        "Tell me about a disagreement with a teammate. How did you resolve it?",
        ("Describe the shared goal, not the other person's character.",
         "Listen to each viewpoint and identify the actual disagreement.",
         "Compare options using evidence and agree on a reversible next step.",
         "Describe the outcome and how the relationship was maintained."),
        "Focus on your actions, not on blaming the other person."),
    "caching": ("System Design & APIs", "system", "System Design",
        "A popular cache key expires and requests overload the database. How would you handle this?",
        ("Explain why concurrent cache misses can flood the source.",
         "Coalesce simultaneous loads for the same key; bound lock waits.",
         "Spread expirations using TTL jitter; consider stale serving only when safe.",
         "Measure database load, latency and cache hit rate under representative traffic."),
        "Discuss stale-data tolerance and failure behavior, not only throughput."),
    "bottlenecks": ("System Design & APIs", "system", "Performance",
        "How would you diagnose a production API whose p95 latency suddenly increased?",
        ("Confirm the affected endpoints, time window and request volume.",
         "Use traces and database query timing to isolate the expensive step.",
         "Change one bottleneck at a time, such as eliminating an N+1 query.",
         "Compare before and after latency and error rates under similar load."),
        "Name the evidence that identified the bottleneck before proposing a fix."),
    "encapsulation": ("OOP & Code Craft", "oop", "Core Concept",
        "Explain encapsulation and how it protects a business invariant.",
        ("Identify private state and the invariant that must always hold.",
         "Expose a small public operation that validates input before changing state.",
         "Avoid returning a mutable reference that bypasses validation.",
         "Test both valid changes and rejected invalid changes."),
        "Private fields alone are insufficient if public methods allow invalid state."),
}
# Stable URLs and historical rubric keys; only editorial copy is replaced.
_ARTICLE_FOCUS = {
    "star":"trade-offs","conflict":"clarity","caching":"trade-offs",
    "bottlenecks":"evidence","encapsulation":"clarity","common-mistakes":"evidence",
    "clear-wording":"clarity","improve-your-answer":"trade-offs",
}
for _slug,_guide in EDITORIAL.items():
    if _guide["meta"]:
        _category,_key,_level,_prompt,_pillars,_focus = _guide["meta"]
        ARTICLE_GUIDES[_slug] = (_category,_key,_level,_prompt,tuple(_pillars),_pillars[0])
        _ARTICLE_FOCUS[_slug] = _focus
ARTICLES = {slug:(article["title"],article["description"],article["lead"],
                  article["before"],article["after"],_ARTICLE_FOCUS[slug])
            for slug,article in EDITORIAL.items()}
ARTICLE_PRACTICE = {
    "star": (
        ("Describe a decision you made with incomplete information. What did you personally own?",
         ("States responsibility", "i,owned,responsible"), ("Names the constraint", "deadline,information,time,risk")),
        ("What alternatives did you consider and what did you trade off?",
         ("Compares alternatives", "instead,alternative,option"), ("Explains trade-off", "risk,because,cost,time")),
        ("How did you verify the outcome and what would you change next time?",
         ("Verifies result", "test,checked,measured,compared"), ("Identifies improvement", "next time,improve,would"))),
    "conflict": (
        ("Describe a disagreement with a teammate and the common goal.",("Names shared goal","goal,objective,shared"),("Explains disagreement","disagree,options,concern")),
        ("How did you handle the other perspective and compare options?",("Listens to teammate","listen,asked,perspective"),("Uses evidence","test,data,criteria")),
        ("How did you document the decision and check the relationship afterward?",("Documents agreement","document,agreed,decision"),("Follows up","follow-up,checked,feedback"))),
    "caching": (
        ("What causes a cache stampede when a popular key expires?",("Identifies concurrent misses","concurrent,simultaneous,miss"),("Explains source load","database,source,load")),
        ("How would request coalescing and TTL jitter help?",("Explains shared refresh","coalesc,singleflight,one request,lock"),("Explains expiration spread","jitter,random,spread")),
        ("When is serving stale data acceptable and how would you verify your solution?",("Addresses freshness","stale,freshness,consistent"),("Measures performance","latency,hit rate,load,error"))),
    "bottlenecks": (
        ("How would you identify which part of a slow API is responsible?",("Uses traces or timings","trace,timing,profile"),("Identifies scope","endpoint,route,percentile")),
        ("How would you verify and address an N+1 query pattern?",("Measures repeated queries","query,count,repeated"),("Proposes batching where appropriate","batch,join,prefetch")),
        ("How would you validate an API optimization before and after release?",("Compares equivalent workload","compare,baseline,load"),("Checks reliability","error,latency,monitor"))),
    "encapsulation": (
        ("Explain encapsulation with a concrete example and invariant.",("Identifies controlled state","state,private,balance"),("Explains invariant","invariant,valid,rule")),
        ("How would a public operation prevent invalid object state?",("Validates input","validat,reject,check"),("Explains state change","method,operation,update")),
        ("How would you test that callers cannot bypass encapsulation?",("Tests invalid input","invalid,reject,test"),("Prevents bypass","private,mutable,reference,access"))),
}

def article_meta(slug):
    title, description, lesson, before, after, focus = ARTICLES[slug]
    category, key, level, prompt, pillars, tip = ARTICLE_GUIDES.get(slug, (
        "Interview Essentials", "essentials", "Answer Skills",
        "How would you explain a decision you made and verify the result?",
        ("Answer the actual question.", "Describe your own action.", "Give a specific example.",
         "Explain how you checked the result."), "Use only measurements you can support."))
    editorial = EDITORIAL[slug]
    reading = [lesson,before,after,*pillars,editorial["analysis"],*editorial["drill"],
               *(paragraph for _,paragraphs in editorial["sections"] for paragraph in paragraphs)]
    minutes = max(1,(len(" ".join(reading).split())+159)//160)
    return {"category":category,"key":key,"level":level,"prompt":prompt,"pillars":pillars,"tip":tip,"minutes":minutes}

LEVELS = {"student": "Intern / Fresh", "entry": "Junior (1–2 yrs)", "mid": "Mid-level (3–5 yrs)",
          "senior": "Senior (5+ yrs)", "lead": "Lead / Executive"}
FOCUSES = {"balanced": "Balanced", "technical": "Technical & domain", "behavioral": "Behavioral & HR",
           "scenario": "Practical scenarios"}
ARTICLE_FOCUSES = {"evidence": "Concrete evidence", "clarity": "Clear wording", "trade-offs": "Trade-offs"}
ADDITIONAL_ROLES = {
    "financial-analyst": ("Financial Analyst", (
        ("Actual expenses are above budget. How would you explain the variance and check its main drivers?",
         "Distinguishes price and volume|price,volume,rate", "Checks the underlying records|reconcile,ledger,invoice"),
        ("How would you build a forecast when sales have become less predictable?",
         "Documents assumptions|assumption,driver,baseline", "Tests a range of outcomes|scenario,sensitivity,range"),
        ("Two reports disagree on monthly revenue. What would you reconcile before briefing leadership?",
         "Aligns the reporting period|period,cutoff,recognition", "Traces discrepancies to source data|ledger,invoice,source"),
    )),
    "civil-engineer": ("Civil Engineer", (
        ("A site condition differs from the reviewed drawing. How would you handle it before work continues?",
         "Records the discrepancy|survey,photos,document", "Seeks formal review|engineer,approval,request for information"),
        ("Two site activities compete for the same access route. How would you plan the work?",
         "Manages sequencing|schedule,sequence,dependencies", "Coordinates access with affected teams|brief,contractors,logistics"),
        ("How would you verify that a completed work item meets its approved specification?",
         "Checks documented acceptance criteria|specification,inspection plan,criteria", "Records verification|test,inspection,sign-off"),
    )),
    "product-manager": ("Product Manager", (
        ("Onboarding completion has fallen. How would you determine which user problem to address first?",
         "Locates the drop in the funnel|funnel,segment,step", "Validates the user problem|interview,research,feedback"),
        ("Engineering can deliver one of two competing features. How would you choose?",
         "Compares user impact and effort|impact,effort,value", "States the trade-off|trade-off,opportunity cost,assumptions"),
        ("How would you decide whether an onboarding experiment is ready to roll out?",
         "Defines a success measure|metric,completion,success", "Checks for negative effects|guardrail,errors,retention"),
    )),
    "data-scientist": ("Data Scientist", (
        ("A model performs well in validation and poorly after release. What would you investigate?",
         "Checks the data distribution|drift,distribution,shift", "Checks how validation represented deployment|split,leakage,time"),
        ("How would you evaluate a model for a rare positive event?",
         "Selects a metric for imbalance|precision,recall,pr auc", "Considers cost and threshold|threshold,cost,false negative"),
        ("How would you decide if a more complex model is worth deploying?",
         "Compares against a baseline|baseline,benchmark,holdout", "Accounts for maintenance or latency|latency,maintenance,cost"),
    )),
    "sales-executive": ("Sales Executive", (
        ("A prospect says your service is too expensive. How would you understand the objection?",
         "Asks about the decision context|budget,decision,priority", "Connects value to a specific outcome|value,outcome,return"),
        ("How would you prioritize a large pipeline with limited time this week?",
         "Qualifies opportunities|fit,stage,likelihood", "Plans the next action|follow-up,next step,timeline"),
        ("A deal stalled after the demo. How would you re-engage the buyer?",
         "Identifies unresolved questions|objection,feedback,decision", "Proposes a concrete next step|meeting,trial,follow-up"),
    )),
    "customer-support": ("Customer Support", (
        ("A frustrated customer reports a repeated issue. How would you handle the conversation?",
         "Acknowledges the problem|acknowledge,listen,understand", "Explains the next step|next step,update,timeline"),
        ("Several reports appear to describe the same incident. How would you triage them?",
         "Checks scope and impact|severity,impact,affected", "Escalates with useful details|reproduce,examples,escalate"),
        ("How would you confirm an issue is resolved before closing a ticket?",
         "Verifies the reported issue|retest,reproduce,confirm", "Communicates resolution|update,explain,customer"),
    )),
    "medical-officer": ("Medical Officer", (
        ("How would you make sure an unresolved concern is communicated clearly at shift handover?",
         "Summarizes the concern and status|status,summary,priority", "Identifies who owns follow-up|owner,follow-up,escalate"),
        ("Two teams disagree about who should follow up a referral. How would you resolve ownership?",
         "Clarifies responsibilities|responsibility,owner,confirm", "Documents the agreed handoff|document,record,handoff"),
        ("After a near miss in a handoff, how would you look for a process improvement?",
         "Reports and reviews the incident|report,review,incident", "Checks whether the process change helps|audit,measure,follow-up"),
    )),
}
GUEST_ROLE_NAMES = {
    "software-engineering": "Software Engineer", "frontend": "Frontend Developer",
    "backend": "Backend Developer", "data-analyst": "Data Analyst", "general-hr": "General Interview",
    **{slug: role[0] for slug, role in ADDITIONAL_ROLES.items()},
}
# Owner-extensible aliases; no speculative curated roles are shipped.
ROLE_KEYWORDS = {}


def resolve_curated_slug(title):
    normalize=lambda value:" ".join(value.casefold().split())
    text=normalize(title)
    if text in GUEST_ROLE_NAMES:return text
    for slug,name in GUEST_ROLE_NAMES.items():
        if text==normalize(name):return slug
    for slug,aliases in ROLE_KEYWORDS.items():
        if slug in GUEST_ROLE_NAMES and any(normalize(alias) and normalize(alias) in text for alias in aliases):
            return slug
    return None


GENERAL = (
    ("Describe a problem you worked on. What did you personally do?", [
        ("Personal action", ("i wrote", "i built", "i tested", "i created", "i compared", "i changed")),
        ("Specific example", ("for example", "request", "customer", "checklist", "release", "query", "test")),
    ]),
    ("What alternatives did you consider, and why did you choose your approach?", [
        ("Alternative considered", ("alternative", "instead", "option", "could have", "trade-off")),
        ("Reason for the choice", ("because", "so that", "to reduce", "to avoid", "cost", "time", "risk")),
    ]),
    ("How did you verify the outcome, and what would you improve next time?", [
        ("Verification", ("checked", "compared", "tested", "measured", "monitored", "reviewed")),
        ("Next improvement", ("next time", "i would", "follow up", "improve", "add")),
    ]),
)


def fallback_questions(slug, focus, article):
    if article in ARTICLE_PRACTICE:
        return [{"text": row[0], "source": "reference", "checks": [
            {"label": label, "terms": terms.split(",")} for label, terms in row[1:]]}
            for row in ARTICLE_PRACTICE[article]]
    if slug in ADDITIONAL_ROLES and not article and focus != "behavioral":
        rows = ADDITIONAL_ROLES[slug][1]
        if focus == "scenario":
            rows = (*rows[1:], rows[0])
        return [{"text": row[0], "source": "reference", "checks": [
            {"label": label, "terms": terms.split(",")}
            for label, terms in (item.split("|", 1) for item in row[1:])
        ]} for row in rows]
    keys = ROLE_LESSONS.get(slug, ())
    if article or focus == "behavioral" or not keys:
        order = {"trade-offs": (1, 2, 0), "evidence": (2, 0, 1)}.get(ARTICLES[article][5] if article else "", (0, 1, 2))
        return [{"text": GENERAL[i][0], "checks": [{"label": label, "terms": terms} for label, terms in GENERAL[i][1]],
                 "source": "reference"} for i in order]
    if focus == "scenario":
        keys = (*keys[1:], keys[0])
    if slug in {"data-analyst", "software-engineering", "frontend", "backend"} and not article and focus != "behavioral":
        if slug == "data-analyst":
            from app.modules.evaluation.data_analyst_reference import RULES
        elif slug == "software-engineering":
            from app.modules.evaluation.software_engineer_reference import RULES
        else:
            from app.modules.evaluation.web_developer_reference import RULES
        return [{"text": RULES[key][0], "checks": rubrics()[key]["role"]["checks"],
                 "source": "reference", "reference_rule": RULES[key][1]} for key in keys]
    rules = [rubrics()[key]["role"] for key in keys or GENERAL_LESSONS]
    return [{"text": rule["question"], "checks": rule["checks"], "source": "reference"} for rule in rules]
