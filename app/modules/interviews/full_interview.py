"""Fourteen-turn extended practice. Curated, response-aware and tool-free.

The original three reference questions remain versioned. Complete extended
role rubrics add four main and five response-aware follow-up assessments.
Other plans keep coaching-only extra turns; closing reflections stay unscored.
"""
import re
from app.modules.evaluation.reference import NO_ANSWER, normalize

FULL_DURATION = 900
FULL_COUNT = 14

# Four additional role-specific interview prompts and an actionable practice outline.
EXTRAS = {
 "software-engineering": [
 ("An API change starts breaking a dependent feature. How would you investigate it?", "Trace the failing request, reproduce the behavior and verify a small fix."),
 ("Two designs solve the same problem. How would you decide between them?", "Compare correctness, maintainability, complexity and measured constraints."),
 ("A teammate proposes a difficult-to-review change. How would you improve the review?", "Separate responsibilities, explain trade-offs and add focused tests."),
 ("How would you monitor a new feature after release?", "Define a meaningful signal, a safe rollout and a rollback condition.")],
 "frontend": [
 ("A keyboard user cannot open a custom menu. How would you debug it?", "Check native controls, focus order, keyboard interaction and accessible state."),
 ("A page becomes slow when many items load. What would you inspect first?", "Measure loading, rendering and requests; reduce unnecessary work."),
 ("An API request fails while a form is being submitted. What should the user see?", "Preserve input, display an accessible error and prevent duplicate submission."),
 ("How would you verify that a new component works on mobile and desktop?", "Check layout, interaction, zoom and actual device behavior.")],
 "backend": [
 ("A retry creates duplicate orders. How would you make the endpoint safe?", "Use an idempotency strategy and an atomic database constraint or transaction."),
 ("A database becomes temporarily unavailable. How should your service behave?", "Use bounded deadlines, clear failure responses and safe recovery."),
 ("A new API feature changes stored data. What would you validate before release?", "Use migrations, authorization, concurrency tests and rollback planning."),
 ("How would you investigate an endpoint that has become much slower?", "Measure request latency, query plans, dependencies and a controlled fix.")],
 "data-analyst": [
 ("Two reports disagree on the same KPI. How would you reconcile them?", "Align definitions, source records, filters and time windows."),
 ("A metric improves after excluding some incomplete records. What would you verify?", "Check the exclusion rule, representativeness and sensitivity to missing data."),
 ("How would you explain a surprising result to a nontechnical stakeholder?", "Describe the finding, its limitation and a useful decision without overstating causality."),
 ("How would you make a recurring analysis reproducible?", "Document source versions, transformations, checks and assumptions.")],
 "data-scientist": [
 ("How would you detect information leaking from training into validation?", "Check split strategy, temporal order and preprocessing fitted on training data only."),
 ("A model's accuracy is high but its minority-class recall is low. What would you change?", "Review class-specific errors, thresholds and the real cost of mistakes."),
 ("How would you test whether an observed model improvement is meaningful?", "Use a held-out baseline and an uncertainty-aware comparison."),
 ("How would you monitor this model after deployment?", "Track data quality, drift, performance and a safe fallback.")],
 "financial-analyst": [
 ("A forecast misses its target repeatedly. What would you investigate?", "Separate assumptions, actual drivers and forecast error."),
 ("How would you compare two projects with different cash-flow timing?", "Use consistent assumptions and discuss the uncertainty of future cash flows."),
 ("A leadership report contains an unexplained variance. How would you communicate it?", "Identify the gap, verify records and distinguish facts from estimates."),
 ("How would you check that a revised budget model remains reliable?", "Reconcile inputs, test scenarios and document the revision.")],
 "civil-engineer": [
 ("Materials arrive with incomplete test documentation. What would you do?", "Hold questionable work, check the specification and obtain formal verification."),
 ("A design change affects another trade. How would you coordinate it?", "Review dependencies and obtain the relevant documented approvals."),
 ("How would you record a site defect so it can be verified and closed?", "Document location, acceptance criteria, evidence and follow-up."),
 ("A planned activity is delayed. How would you assess the schedule impact?", "Review dependencies, constraints and revised sequencing with the team.")],
 "product-manager": [
 ("Users request a popular feature but research shows a different problem. What would you do?", "Compare evidence, clarify desired outcomes and explain the trade-off."),
 ("An experiment improves conversion but increases support tickets. How would you decide?", "Compare success metrics, guardrails and customer impact."),
 ("How would you communicate a scope change to engineering and stakeholders?", "State the goal, decision, constraints and changed acceptance criteria."),
 ("How would you evaluate a release after its first month?", "Compare baseline, outcomes, feedback and follow-up decisions.")],
 "sales-executive": [
 ("A customer has no clear buying timeline. How would you qualify the opportunity?", "Clarify need, decision process and a mutually agreed next action."),
 ("A prospect compares you with a cheaper competitor. How would you respond?", "Understand the comparison and explain relevant value without unverified promises."),
 ("How would you prepare for a renewal conversation?", "Review customer outcomes, risks and agreed goals."),
 ("How would you evaluate whether your outreach process is improving?", "Compare response quality, conversion stages and learnings.")],
 "customer-support": [
 ("An issue cannot be resolved on the first call. How would you set expectations?", "Explain the next action, ownership and a realistic update time."),
 ("A customer reports a bug you cannot reproduce. What would you ask?", "Collect safe, relevant reproduction details and verify the reported behavior."),
 ("How would you handle a tense escalation between two teams?", "Clarify ownership, share evidence and coordinate a resolution."),
 ("How would you identify repeated support problems worth fixing?", "Group verified reports and track impact and recurrence.")],
 "medical-officer": [
 ("An important status update is missing during a handover. How would you clarify it?", "Verify information through the appropriate team and document ownership."),
 ("Two records appear inconsistent. How would you resolve the discrepancy safely?", "Check original records, consult the responsible team and document corrections."),
 ("How would you communicate an unresolved operational issue at a team meeting?", "Summarize verified facts, urgency and next responsible action."),
 ("How would you assess a change intended to improve handover quality?", "Define a process measure, review feedback and monitor unintended effects.")],
 "general-hr": [
 ("Tell me about a time you received difficult feedback. How did you respond?", "Describe the situation, your actions and what changed."),
 ("How would you prioritize two urgent responsibilities?", "Clarify deadlines, trade-offs and communicate the decision."),
 ("Describe a mistake that taught you something important.", "Take ownership, explain the correction and describe a verified improvement."),
 ("How would you prepare to succeed in a new role?", "Identify success criteria, learning priorities and ways to check progress.")],
}

# Probe pairs for the first three reference questions. A stronger prior answer
# triggers a reasoning/trade-off probe; otherwise prompt a specific missing step.
PROBES = {
 "software-engineering":[("What should the caller see when the reservation is rejected?","How would you prove that rejection leaves inventory unchanged?"),("What exact input and outcome would you put in the test?","How would you make that regression test fail before applying the fix?"),("How would you choose the first known passing version?","How would you confirm the identified commit actually caused the regression?")],
 "frontend":[("What would you check on a 200 percent zoomed form?","How would you verify both keyboard order and reflow?"),("How could you reproduce two responses arriving in the wrong order?","How would you test that a stale request cannot change the selected role?"),("How would a screen-reader user know the microphone is muted?","How would you test that control without a mouse?")],
 "backend":[("How would the client display an empty successful response?","What retry policy would protect the service during a temporary outage?"),("What prevents two requests from reserving the same last seat?","How would you verify that only one reservation succeeded?"),("Which fields identify one enrollment in a specific term?","How would you test that a duplicate enrollment is rejected?")],
 "data-analyst":[("Why might a score count be lower than a session count?","How would you verify those totals on a small sample?"),("What would the joined row contain for a candidate with no interviews?","How would you check the counting query with an unmatched candidate?"),("What would you investigate before replacing a missing score?","How would you compare the result under different missing-data assumptions?")],
 "data-scientist":[("Which validation detail would you examine first?","How would you confirm that drift explains the performance change?"),("Which metric reflects the rare-event errors?","How would you choose a threshold given different error costs?"),("What baseline would you compare against?","How would you weigh a small gain against operational cost?")],
 "financial-analyst":[("Which records would help explain the variance?","How would you confirm the main driver rather than assume it?"),("What assumptions would you record in the forecast?","How would you test sensitivity to the uncertain assumptions?"),("What would you reconcile first when revenue differs?","How would you show the remaining uncertainty in the report?")],
 "civil-engineer":[("What would you document before work continues?","How would you verify that the revised approach received proper review?"),("How would you sequence the competing activities?","What would you do if the access conflict returned?"),("Which acceptance evidence would you check?","How would you document an item that fails inspection?")],
 "product-manager":[("Which user step would you investigate first?","How would you validate that the drop represents a real user problem?"),("How would you compare the two competing features?","Which trade-off would you explain to stakeholders?"),("Which success measure would you choose?","What guardrail would prevent a misleading rollout decision?")],
 "sales-executive":[("What question would clarify the buyer's objection?","How would you connect the value to a verified customer outcome?"),("How would you identify a qualified opportunity?","What specific next step would you set for the highest priority deal?"),("What would you ask to understand the stalled decision?","How would you agree on a useful next action with the buyer?")],
 "customer-support":[("How would you acknowledge the reported issue?","What specific update would you promise without overstating the timeline?"),("What would you check to understand the incident's scope?","What exact details would make escalation useful?"),("How would you verify resolution with the customer?","How would you document a recurrence after closing the ticket?")],
 "medical-officer":[("What information would you confirm at handover?","How would you verify that follow-up ownership is clear?"),("Who needs to agree on the referral responsibility?","How would you record the agreed handoff accurately?"),("How would you report the concern through the appropriate process?","How would you verify the process change helped?")],
 "general-hr":[("What part of that task did you personally own?","What evidence would demonstrate the result?"),("Which alternative did you seriously consider?","What trade-off made your final choice reasonable?"),("How would you verify the outcome?","What would you do differently based on the result?")],
}

GENERIC_PROBES=[("What did you do personally in that situation?","What concrete evidence would support your result?"),("Can you give one specific example of that decision?","What trade-off would change your decision?"),("How would you check that your approach worked?","What would you improve if you repeated the task?")]

def build_questions(slug, focus, article, level):
    from app.modules.interviews.guest_content import fallback_questions, GUEST_ROLE_NAMES
    if article:
        from app.modules.interviews.article_interview import article_questions
        return article_questions(article,True)
    core = [dict(q,kind="core") for q in fallback_questions(slug,focus,article)]
    role = GUEST_ROLE_NAMES.get(slug,"Software Engineer")
    if focus=="behavioral":
        extras=[
            (f"Describe a disagreement you might face as a {role}. How would you handle it?", "Describe your contribution, the conversation and the outcome."),
            (f"As a {role}, how would you prioritize two urgent commitments?", "Clarify urgency, communicate trade-offs and check the result."),
            (f"Describe feedback that helped you improve as a {role} or a learner.", "Explain your action and the observable change."),
            ("Tell me about a mistake you learned from.", "Take ownership, explain the correction and verify the improvement."),
        ]
    else:
        extras=EXTRAS.get(slug,EXTRAS["general-hr"])
    core.extend({"text":q,"source":"practice","kind":"core","checks":[],"guidance":tip} for q,tip in extras)
    if len(core)!=7:raise ValueError("Full interview requires seven main questions")
    probes=GENERIC_PROBES if article or focus=="behavioral" else PROBES.get(slug,GENERIC_PROBES)
    # Scenario focus rotates the first three current role topics.
    rotate=focus=="scenario" and not article and slug!="general-hr"
    if rotate:probes=[*probes[1:],probes[0]]
    probes=list(probes)+[
        ("What is the first concrete action you would take in that scenario?", "What would you test to make sure that approach worked?"),
        ("What assumption would you check before acting?", "What trade-off would make you change the approach you just described?"),
    ]
    from app.modules.evaluation.extended_reference import full_role_specs,attach,VERSION,FRONTEND_VERSION
    specs=full_role_specs(slug,focus,article)
    rubric_slug="behavioral" if focus=="behavioral" else slug
    result=[]
    for i,q in enumerate(core):
        original=(i+1)%3 if rotate and i<3 else i
        key=(rubric_slug,original,"core")
        if key in specs:
            attach(q,key,specs[key])
        result.append(q)
        if i<5:
            partial,strong=probes[i]
            result.append({"text":partial,"source":"follow-up","kind":"follow-up","checks":[],
                           "parent_index":len(result)-1,"probe_partial":partial,"probe_strong":strong,
                           "guidance":"Use a specific action or example from your previous answer; explain the reasoning and how you would verify the outcome."})
            if specs:
                result[-1]["probe_rubrics"]={v:{"key":[rubric_slug,original,v],"spec":specs[(rubric_slug,original,v)],"version":FRONTEND_VERSION if rubric_slug=="frontend" else VERSION}
                                               for v in ("partial","strong")}
    result.extend([
        {"text":f"Before we finish, which skill would you most like to improve for a {role} position? Why?",
         "source":"closing","kind":"closing","checks":[],"guidance":"Choose one realistic skill and explain what you would practise next."},
        {"text":"Thank you for walking me through your thinking. What final point would you like an interviewer to remember about your approach?",
         "source":"closing","kind":"closing","checks":[],"guidance":"Give a concise final point backed by an example rather than an unsupported claim."},
    ])
    assert len(result)==FULL_COUNT
    return result

def prepare_followup(state,index):
    """Choose the next probe from the immediately preceding saved answer.
    Never insert untrusted transcript text into the interviewer prompt.
    """
    if not 0<index<len(state["questions"]):return
    slot=state["questions"][index]
    if slot.get("kind")!="follow-up" or slot.get("parent_index")!=index-1:return
    row=state["answers"][index-1]
    text=normalize(row.get("text",""))
    coverage=row.get("coverage")
    parent=state["questions"][index-1]
    if (row.get("skipped") or not text or NO_ANSWER.match(text)
            or text==normalize(parent["text"]) or (coverage or {}).get("noEvidence")):
        slot["text"]="Let's approach that from another angle. "+slot["probe_partial"]
        slot["probe_basis"]="no captured substantive answer"
    elif coverage is not None:
        strong=coverage["matched"]==coverage["total"] and coverage["total"]>0
        slot["text"]=(slot["probe_strong"] if strong else slot["probe_partial"])
        slot["probe_basis"]="demonstrated reference points" if strong else "reference point not demonstrated"
    else:
        # This is conversational selection, not semantic scoring.
        from app.modules.evaluation.full_coaching import substantive
        stop={"a","an","and","are","as","at","be","by","can","could","did","do","does","for","from",
              "had","has","have","how","i","if","in","is","it","of","on","or","should","that","the",
              "their","them","then","there","these","they","this","to","was","we","what","when","where",
              "which","who","why","will","with","would","you","your"}
        topic_terms=set(re.findall(r"\w+",normalize(parent["text"])))-stop
        answer_terms=set(re.findall(r"\w+",text))-stop
        # A reasoning cue alone is not enough to advance an unscored probe:
        # require a substantive answer with a topic word; this is not a grade.
        strong=(substantive(row.get("text",""),parent["text"])
                and len(re.findall(r"\w+",text))>=8
                and bool(topic_terms & answer_terms)
                and bool(re.search(r"\b(?:because|tested|verified|measured|checked|so that|for example)\b",text)))
        slot["text"]=slot["probe_strong"] if strong else slot["probe_partial"]
        slot["probe_basis"]="reasoning or verification cue" if strong else "request a more concrete explanation"
    parent_points=parent.get("guidance") or "; ".join(c["label"] for c in parent.get("checks",[]))
    probe=slot["text"].lower()
    next_step=("State the expected outcome, the concrete test or record you would use, and what would count as success."
               if re.search(r"\b(?:verify|test|confirm|prove|check)\b",probe)
               else "Answer the selected follow-up directly; name a specific action, decision or trade-off and its reason.")
    slot["guidance"]=next_step+(" Related main-question reference: "+parent_points if parent_points else "")
    if slot.get("probe_rubrics"):
        from app.modules.evaluation.extended_reference import attach,LEGACY_VERSION
        variant="strong" if slot["text"]==slot["probe_strong"] else "partial"
        frozen=slot["probe_rubrics"][variant]
        attach(slot,frozen["key"],frozen["spec"],frozen.get("version",LEGACY_VERSION))
    if state.get("dialogue_version"):
        from .dialogue import VERSION as DIALOGUE_VERSION, adapt_probe
        if state.get("dialogue_version")==DIALOGUE_VERSION:
            slot.pop("dialogue_cue",None)
            if slot.get("probe_basis")!="no captured substantive answer":
                adapt_probe(parent,row,slot,"strong" if slot["text"]==slot["probe_strong"] else "partial")
