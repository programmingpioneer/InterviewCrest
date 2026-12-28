"""Editorial article reference cards and scenario plans.

Each card matches an affirmative, substantive clause using two explicit
concept/action conditions. The sample is an engineering fixture, not a model
answer requirement. Human calibration and broader paraphrase review remain due.
"""
import re

def card(label, action, detail, example, outline, contradiction=None):
    # A pattern consumes the exact clause, not a fabricated or normalized quote.
    a,b=rf"\b(?:{action})\b",rf"\b(?:{detail})\b"
    pattern=rf"^(?=.*{a})(?=.*{b}).+"
    reject=rf"(?:^|[.!?;]\s*)(?=[^.!?;]*\b(?:not|never|cannot|can't|no need|skip)\b)(?=[^.!?;]*{a})(?=[^.!?;]*{b})[^.!?;]+"
    if contradiction:reject=rf"(?:{reject})|(?:{contradiction})"
    return {"label":label,"pattern":pattern,"reject":reject,"example":example,"outline":outline}

# (Prompt, first card index, second card index). Seven main prompts and both
# alternatives for the five response-aware follow-ups.
PLANS={}
def plan(slug,cards,main,probes):
    assert len(main)==7 and len(probes)==5 and len(cards)>=6
    assert all(a!=b and 0<=a<len(cards) and 0<=b<len(cards) for _,a,b in [*main,*(p for pair in probes for p in pair)])
    PLANS[slug]={"cards":cards,"main":main,"probes":probes}

plan("star",[
 card("Personal responsibility",r"I (?:owned|led|handled|was responsible for)|my responsibility was",r"task|project|decision|delivery|feature|assignment|component","I owned the checkout feature.","State the responsibility you personally handled."),
 card("Concrete constraint",r"had only|limited|due by|required by|within|deadline was",r"days?|hours?|deadline|time|budget|information","We had only two days before release.","Name the actual constraint and its impact."),
 card("Alternatives compared",r"compared|considered|weighed|evaluated",r"alternatives?|options?|approaches|two designs|two methods","I compared two alternative designs.","Compare actual alternatives rather than listing one action."),
 card("Trade-off explained",r"accepted|traded|sacrificed|chose|prioritized",r"risk|cost|speed|quality|delay|freshness|scope","I accepted higher cost to reduce delay.","Explain the cost or risk you accepted and why."),
 card("Specific personal action",r"I (?:implemented|wrote|built|changed|ran|created|fixed|tested)",r"script|checklist|test|query|prototype|validation|feature|report|component","I wrote a regression test.","Describe a concrete action you took."),
 card("Result verification",r"verified|tested|checked|confirmed|compared|measured",r"original failure|expected outcome|baseline|before and after|result|acceptance criteria","I verified the original failure was resolved.","Describe a repeatable verification of the result."),
 card("Next improvement",r"next time|next attempt|in a repeat|if I repeated",r"would|plan to|will", "Next time I would test the edge cases earlier.","Name one specific improvement for a repeat attempt."),
 card("Honest observed result",r"observed|recorded|measured|documented",r"remaining uncertainty|test result|actual result|measured change|error rate|response time","I documented the remaining uncertainty.","Report an observed result or acknowledge measurement limits.")
],[
 ("Describe a decision you made with incomplete information. What did you own and what constraint mattered?",0,1),
 ("What alternatives did you consider, and what trade-off did you accept?",2,3),
 ("How did you verify the outcome, and what would you change next time?",5,6),
 ("In that situation, what was your responsibility and what did you actually do?",0,4),
 ("How did the deadline or another constraint influence the trade-off?",1,3),
 ("What concrete action did you take, and how did you check its result?",4,5),
 ("What can you honestly report about the outcome, and what would you improve next?",7,6)
],[
 (("Can you name your responsibility and one action you took?",0,4),("Which constraint changed the trade-off you accepted?",1,3)),
 (("Can you compare two genuine options and explain the trade-off?",2,3),("What trade-off would you accept and how would you verify its effect?",3,5)),
 (("What did you check and what would you do differently next time?",5,6),("What result can you honestly report and what improvement comes next?",7,6)),
 (("What action was yours, and what did you personally own?",4,0),("What did you implement and how did you verify it?",4,5)),
 (("What constraint mattered, and which alternative did you consider?",1,2),("What trade-off did you accept and what outcome evidence can you report?",3,7))
])

plan("conflict",[
 card("Shared goal",r"shared goal|common goal|agreed objective|common objective",r"deliver|improve|solve|reduce|meet|finish|ship","Our shared goal was to deliver a reliable release.","State the common practical objective."),
 card("Specific disagreement",r"disagreed|disagreement|different views|different approaches",r"design|scope|schedule|schema|priority|approach|option","We disagreed about the database schema.","Explain the actual decision under dispute."),
 card("Listened to other perspective",r"asked|listened|heard|clarified|invited",r"their concerns|their constraints|other viewpoint|teammate's perspective|each person's reasoning","I asked about their constraints.","Invite and understand the other person's practical concerns."),
 card("Evidence comparison",r"compared|evaluated|tested|checked",r"criteria|query patterns|data|evidence|measurements|prototype results","We compared options against the agreed criteria.","Compare alternatives using common evidence."),
 card("Reversible next step",r"proposed|agreed to|suggested|ran|trialed",r"small prototype|pilot|trial|experiment|time-boxed test","I proposed a small prototype.","Agree on a limited reversible test."),
 card("Decision documented",r"documented|recorded|wrote down|agreed on",r"decision|decision owner|agreement|next steps|responsibility","We documented the decision and owner.","Record the decision and next responsible action."),
 card("Follow-up",r"followed up|checked in|revisited|asked",r"afterward|next meeting|next day|feedback|remaining concerns","I followed up at the next meeting.","Check what changed and whether concerns remain."),
 card("Respectful discussion",r"acknowledged|summarized|restated|recognized",r"concern|viewpoint|perspective|constraint","I acknowledged the other viewpoint.","Summarize the other viewpoint without blaming the person.")
],[
 ("Describe a disagreement with a teammate and the common goal.",0,1),
 ("How did you handle the other perspective and compare options?",2,3),
 ("How did you document the decision and check the relationship afterward?",5,6),
 ("How would you acknowledge the other perspective and clarify their concerns?",7,2),
 ("How would you compare alternatives and propose a reversible next step?",3,4),
 ("What practical disagreement would a small trial help resolve?",1,4),
 ("How would you record the agreed decision and follow up afterward?",5,6)
],[
 (("What was the shared goal and what decision did you disagree about?",0,1),("How would you acknowledge the other perspective and keep the shared goal clear?",7,0)),
 (("How would you ask the teammate about constraints and compare evidence?",2,3),("What evidence would support a reversible trial?",3,4)),
 (("What would you document and whom would you follow up with?",5,6),("What observable result and remaining concerns would you check against agreed criteria?",3,6)),
 (("How would you acknowledge and clarify the other viewpoint?",7,2),("How would you listen and then compare options using a common criterion?",2,3)),
 (("Which small trial would you propose and what evidence would you compare?",4,3),("How would you record the decision from that trial and follow up?",5,6))
])

plan("caching",[
 card("Simultaneous cache misses",r"many|multiple|concurrent|simultaneous|several",r"miss(?:es)? (?:the )?same (?:expired )?key|same key expires|same expired key","Many requests miss the same expired key.","Explain that concurrent requests miss the same key."),
 card("Source overload",r"each request|independent refresh|duplicate recomputation|recompute independently|every request",r"database|origin|source|backend","Each request recomputes from the database.","Explain how duplicate refreshes overload the source."),
 card("Per-key coalescing",r"one refresh|single refresh|singleflight|coalesce",r"per key|same key|other requests wait|one request fetches","Allow one refresh per key so other requests wait.","Use one shared refresh per key.",r"\b(?:should|must|would)\b.{0,30}\b(?:each|every) request\b.{0,40}\b(?:refresh|recompute|fetch)\w*\b"),
 card("Expiration jitter",r"randomize|jitter|randomized|spread",r"ttl|expiration|expiry|expirations","Randomize TTL to spread expirations across keys.","Spread expirations rather than synchronizing keys."),
 card("Freshness decision",r"only when|if|provided that|when",r"freshness tolerance|freshness requirements allow|slightly stale data (?:is )?acceptable|staleness (?:is )?tolerated","Serve stale data only when freshness tolerance allows it.","Only serve stale data when correctness tolerates it.",r"\b(?:serve|return|use)\b.{0,45}\bstale\b.{0,75}\b(?:even when|regardless of)\b.{0,45}\b(?:strict|strong|freshness)\b"),
 card("Concurrent expiry test",r"simulate|reproduce|load test|test",r"simultaneous expiry|concurrent misses|popular key expires|burst at expiry","Simulate simultaneous expiry under load.","Reproduce the burst with representative concurrent traffic."),
 card("Measured source and latency",r"compare|measure|track|monitor",r"database (?:load|reads|queries)|source load|p95 latency|cache hit rate","Compare database load and p95 latency.","Measure source load and user-facing performance."),
 card("Bounded wait/fallback",r"bounded|limit|timeout|deadline|fall back",r"wait|lock|refresh failure|retry|fallback","Use a bounded lock wait and fallback on refresh failure.","Bound waiting and define behavior when refresh fails.")
],[
 ("What causes a cache stampede when a popular key expires, and why does the source become overloaded?",0,1),
 ("How would request coalescing and TTL jitter help?",2,3),
 ("When is serving stale data acceptable, and what metrics would you track?",4,6),
 ("If refresh takes too long, how would you coordinate requests and bound waiting?",2,7),
 ("How would you reproduce the expiry burst and measure the change?",5,6),
 ("When might stale serving be safe, and what fallback should a refresh failure have?",4,7),
 ("How could you spread expiration times and test simultaneous misses?",3,5)
],[
 (("What happens when concurrent requests miss the same key, and where does the load go?",0,1),("How would you reproduce that expiry burst and measure its source impact?",5,6)),
 (("What does a per-key shared refresh do, and why add randomized expiry?",2,3),("How would you keep the shared refresh safe when it stalls?",2,7)),
 (("When can data be stale, and what refresh failure fallback would you use?",4,7),("What traffic scenario and metrics would verify the stale-serving approach?",5,6)),
 (("How would other requests wait for one refresh, and when should waiting end?",2,7),("How would you test a burst and measure the database load?",5,6)),
 (("How would you simulate the burst and protect the source with coalescing?",5,2),("How would you compare metrics and spread expiry to avoid synchronized load?",6,3))
])

plan("bottlenecks",[
 card("Defines slowdown scope",r"identify|confirm|check|compare",r"affected endpoint|affected route|time window|p95 latency|traffic volume","Identify the affected endpoint and time window.","Define the affected routes, time and request population."),
 card("Isolate slow span",r"trace|traces|tracing|profile|timing",r"slow span|database span|dependency span|query timing|request path|expensive step","Use traces to identify the slow database span.","Trace requests to isolate the expensive step."),
 card("N+1 query evidence",r"count|measure|inspect|compare|observe",r"repeated queries|query count|per-row queries|one query per item|n\\+1 queries","Measure repeated queries per request.","Measure whether the query count grows with returned items."),
 card("Targeted batching",r"batch|prefetch|join|eager load|eager loading",r"related rows|repeated queries|related records|n\\+1|queries","Batch related rows into fewer queries.","Choose a targeted fix only after confirming the query pattern."),
 card("Comparable baseline",r"compare|repeat|retest|benchmark",r"same workload|equivalent requests|similar load|baseline|before and after","Compare before and after under the same workload.","Compare equivalent workload and baseline."),
 card("Reliability guardrail",r"monitor|measure|check|verify|track",r"error rates?|failure rate|saturation|timeouts|availability","Monitor error rates and saturation.","Check errors and saturation alongside latency."),
 card("Dependency or pool wait",r"inspect|measure|trace|check",r"connection wait|pool wait|external dependency|upstream latency|network timing","Measure connection wait time and upstream latency.","Distinguish application work from dependency or pool waiting."),
 card("Controlled rollback",r"roll back|rollback|revert|disable the change|controlled rollout",r"error|regression|threshold|baseline|latency","Roll back if the error threshold is exceeded.","Set a rollback condition for a targeted change.")
],[
 ("How would you identify the scope and expensive step of a slow API?",0,1),
 ("How would you verify and address an N+1 query pattern?",2,3),
 ("How would you validate an API optimization under equivalent load and check reliability?",4,5),
 ("How would you trace a slow request and distinguish connection waiting from application work?",1,6),
 ("What query evidence would justify a targeted batching change?",2,3),
 ("How would you compare the rollout with baseline and decide when to roll back?",4,7),
 ("What dependency and reliability measurements would you keep after launch?",6,5)
],[
 (("Which endpoint or period changed, and how would you trace the slow span?",0,1),("What would you inspect in traces if pool or dependency waiting is high?",1,6)),
 (("What query-count evidence would support batching related records?",2,3),("How would you verify that a batching fix improved the same workload?",3,4)),
 (("How would you compare equivalent requests while monitoring failures?",4,5),("Which guardrail would trigger rollback even if latency improved?",5,7)),
 (("How would you identify slow spans and dependency wait?",1,6),("What measurements would help determine scope and pool waiting?",0,6)),
 (("What repeated-query evidence would justify batch loading?",2,3),("How would you compare the queries and establish a baseline for the next test?",2,4))
])

plan("encapsulation",[
 card("Controlled private state",r"keep|store|hide|holds?|maintain",r"balance private|private balance|private state|private field|state private","Keep the balance private behind the object.","Keep the state behind an object boundary."),
 card("Business invariant",r"must remain|must be|stays|ensure|preserve|requires",r"nonnegative|at least zero|valid balance|within bounds|business invariant","The balance must remain nonnegative.","Name the invariant that valid state must satisfy."),
 card("Input validation",r"validate|reject|check",r"invalid amount|nonpositive amount|insufficient funds|input amount|invalid input","Reject a nonpositive amount before withdrawal.","Validate inputs and available funds."),
 card("State unchanged on failure",r"leave|keep|remains|stays|preserve",r"balance unchanged|state unchanged|original state|previous balance","Leave the balance unchanged after rejection.","A rejected operation must preserve prior state."),
 card("Avoid mutable bypass",r"return a copy|defensive copy|immutable view|read-only view|immutable snapshot",r"internal state|collection|caller|reference|data","Return a defensive copy of internal state.","Do not expose a mutable reference to internal state."),
 card("Test valid operation",r"test|verify|assert|check",r"valid withdrawal|valid deposit|valid amount|expected balance","Test a valid withdrawal and expected balance.","Verify valid operations update state correctly."),
 card("Test invalid operation",r"test|verify|assert|check",r"invalid withdrawal|invalid deposit|insufficient funds|nonpositive|rejected input","Test an invalid withdrawal for insufficient funds.","Verify rejected operations and check resulting state."),
 card("Small public interface",r"expose|provide|use|call",r"public methods?|public operations?|public deposit and withdraw methods|deposit methods?|withdraw methods?|validated methods?","Expose public deposit and withdraw methods.","Expose a small validated public interface.")
],[
 ("Explain encapsulation with a concrete state and business invariant.",0,1),
 ("How would a public operation prevent invalid object state?",2,3),
 ("How would you test invalid input and prevent callers bypassing the object boundary?",6,4),
 ("How would you design the private balance and its public interface?",0,7),
 ("What validation should a withdrawal perform and what invariant must hold?",2,1),
 ("How would you test both valid and rejected operations?",5,6),
 ("How would you return object data safely while preserving state after rejection?",4,3)
],[
 (("Which state is private, and what invariant does it enforce?",0,1),("How would a public operation keep the state valid?",7,1)),
 (("What input would you reject, and what happens to balance afterward?",2,3),("How would you test the invalid operation and previous balance?",6,3)),
 (("How would you test invalid input and avoid a mutable reference?",6,4),("How would you test both valid and invalid operations?",5,6)),
 (("What private state and public operation would you expose?",0,7),("What public operation validates input before changing state?",7,2)),
 (("Which input is invalid, and which business invariant must remain true?",2,1),("How would you assert the state is unchanged after rejection?",6,3))
])

plan("common-mistakes",[
 card("Direct answer first",r"start|lead|begin",r"direct answer|answer to the question|main point","Start with the direct answer to the question.","Answer the actual question before adding detail."),
 card("Personal contribution",r"I (?:wrote|built|fixed|changed|created|implemented|organized)",r"script|report|validation|checklist|component|schedule|query","I fixed the validation check.","Describe what you personally changed."),
 card("Concrete example",r"for example|specific example|one instance",r"request|customer|course|project|record|case|feature","For example, one request returned an invalid result.","Give one detail the interviewer can check."),
 card("Verified outcome",r"verified|checked|tested|measured|confirmed",r"result|original failure|expected outcome|before and after|baseline","I verified the original failure was resolved.","Explain how the outcome was checked."),
 card("Acknowledges uncertainty",r"unsure|uncertain|unfamiliar|need more information",r"would verify|would check|would confirm|would investigate","If uncertain, I would verify the source records.","Acknowledge uncertainty and explain a concrete check."),
 card("Reason for decision",r"chose|selected|prioritized|decided",r"because|trade-off|constraint|risk|deadline","I chose the simpler approach because of the deadline.","Give the reason for a decision and trade-off."),
 card("Clarifies question",r"ask|clarify|confirm",r"question scope|requirement|what the interviewer means|assumption","I would clarify the question scope first.","Clarify unclear requirements before answering."),
 card("Concise revision",r"revise|shorten|remove|replace",r"vague claim|unnecessary detail|filler|long introduction","Replace the vague claim with a specific sentence.","Remove filler or unclear claims.")
],[
 ("How would you answer a broad question directly and clarify ambiguous requirements?",0,6),
 ("How would you replace a vague team claim with your own action and concrete example?",1,2),
 ("How would you check your result and respond when uncertain?",3,4),
 ("How would you give a concise answer while explaining your decision?",7,5),
 ("What would you say first and which personal action belongs in the answer?",0,1),
 ("How would a specific example and a verified result improve your explanation?",2,3),
 ("How would you clarify an unclear question and handle an uncertain answer?",6,4)
],[
 (("How would you begin directly and ask one clarifying question?",0,6),("How would you remove filler and state your own contribution?",7,1)),
 (("What action was yours and what concrete example supports it?",1,2),("What personal action and verification would make the claim credible?",1,3)),
 (("What outcome would you verify and how would you acknowledge uncertainty?",3,4),("What assumption would you clarify before checking the result?",6,3)),
 (("Which vague wording would you replace and what reason would you give?",7,5),("How would you explain the decision directly and support it with a reason?",0,5)),
 (("What direct answer and personal action would you lead with?",0,1),("How would you support your contribution with an example and checked result?",2,3))
])

plan("clear-wording",[
 card("Specific action verb",r"I (?:wrote|implemented|built|fixed|created|organized|changed|designed)",r"checklist|script|report|component|test|handoff|validation","I wrote a handoff checklist.","Use a specific verb that identifies the action."),
 card("Names the object or detail",r"named|specified|described|identified|included",r"endpoint|component|record|step|task|specific detail|field","I identified the specific endpoint that failed.","Name the affected object or concrete detail."),
 card("Outcome verified",r"tested|verified|checked|measured|compared",r"original issue|result|expected outcome|baseline|before and after","I tested the original issue after the change.","Describe a checkable result."),
 card("Measurement honesty",r"only use|only report|report only|state|acknowledge",r"measured figures|actual measurements|measured numbers|unknown measurement|measurement limits","Only report measured figures.","Use numbers only if genuinely measured.",r"\b(?:invent|fabricate|guess)\w*\b.{0,40}\b(?:number|metric|figure|measurement)s?\b"),
 card("Leads with action",r"lead|start|begin",r"personal action|action verb|what I did|main action","Lead with the personal action.","Start with your own action."),
 card("Owns an individual task",r"my responsibility|I owned|I handled|I was responsible for",r"task|handoff|project|assignment|feature|step","I owned the handoff task.","Separate your contribution from the team's outcome."),
 card("States practical change",r"changed|reduced|improved|resolved|replaced",r"handoff steps|missing validation|duplicate work|unclear instructions|failed requests","The change reduced duplicate work.","Describe what changed, without an invented metric."),
 card("Removes vague wording",r"replace|remove|rewrite|avoid",r"vague claim|helped the team|worked on|generic statement|filler","Replace the vague claim helped the team.","Replace generic wording with the actual contribution.")
],[
 ("How would you replace 'I helped the team' with your own action and responsibility?",0,5),
 ("What detail would make the action specific, and how would you describe what changed?",1,6),
 ("How would you verify the result and avoid unsupported numbers?",2,3),
 ("How would you lead with your action and remove vague wording?",4,7),
 ("How would you name the object you worked on and your actual action?",1,0),
 ("How would you separate personal responsibility from the team's result?",5,6),
 ("How would you describe a changed outcome and report only verified measurements?",6,3)
],[
 (("What verb shows the work you did and which task did you own?",0,5),("What specific detail would clarify your action and how could you verify it?",1,2)),
 (("What affected object and practical change would you name?",1,6),("What result would you check and how would you distinguish a real measurement?",2,3)),
 (("How did you check the result and which figures may you report?",2,3),("How would you describe the observed change when measurement was limited?",6,3)),
 (("What vague phrase would you remove and what would you lead with?",7,4),("Which concrete action and responsibility would make the opening clearer?",0,5)),
 (("Which object or step and action verb belong in the sentence?",1,0),("How would you verify the outcome and avoid unsupported measurements?",2,3))
])

plan("improve-your-answer",[
 card("Identifies missing criterion",r"identify|choose|pick|select|review",r"missing point|missing criterion|feedback point|weak part|gap in the answer","Choose one missing criterion from the feedback.","Pick one missing point from the previous answer."),
 card("Revises concrete detail",r"add|rewrite|revise|include|replace",r"specific example|concrete detail|reason for decision|personal action|actual step","Add a concrete detail about the action.","Revise the answer with a specific detail."),
 card("Repeats aloud",r"practice|practise|rehearse|repeat",r"same question|same skill|answer aloud|spoken answer","Practise the same question aloud.","Practice the same skill again, preferably aloud."),
 card("Compares attempts",r"compare|review|contrast|check",r"previous answer|first answer|new answer|before and after|earlier attempt","Compare the new answer with the previous answer.","Compare equivalent attempts rather than unrelated scores."),
 card("Explains trade-off",r"chose|selected|accepted|prioritized",r"because|trade-off|cost|risk|deadline","I chose the existing queue because of the deadline.","Explain why the option was chosen and what it cost."),
 card("Verifies improvement",r"verify|measure|check|test|confirm",r"missing point|reference point|criterion|actual outcome|test result","Verify that the missing reference point is now explained.","Check whether the intended improvement appears in the answer."),
 card("One focused next step",r"next time|next attempt|next practice",r"one specific improvement|focus on|would add|would explain|would verify","Next time I would add the decision reason.","Choose a focused action for the next attempt."),
 card("Avoids scripted fabrication",r"use|keep|describe|state",r"own words|real example|actual experience|observed evidence","Use your own words and a real example.","Use authentic evidence and your own words.")
],[
 ("How would you select one weak point from feedback and revise the answer?",0,1),
 ("How would you practise the same question and compare the two attempts?",2,3),
 ("How would you check that your revision covers the missing point and choose a next step?",5,6),
 ("How would you improve a vague decision answer without inventing a story?",4,7),
 ("Which missing point would you choose and how would you verify the revision?",0,5),
 ("How would you add a meaningful concrete detail and then rehearse the revised answer?",1,2),
 ("How would you compare attempts and decide your next improvement?",3,6)
],[
 (("What feedback gap would you choose and which concrete detail would you add?",0,1),("How would you verify the selected missing point is addressed?",0,5)),
 (("How would you repeat the same skill and compare the answer?",2,3),("What evidence would you check and how would you compare attempts?",5,3)),
 (("What criterion would you check and what would you improve next?",5,6),("How would you choose the next improvement and use your own words?",6,7)),
 (("What trade-off would you explain and which real example would support it?",4,7),("How would you add a concrete decision detail and check the outcome?",1,5)),
 (("Which feedback point would you choose and what would you check?",0,5),("How would you practise it again and compare the earlier answer?",2,3))
])

# Conservative natural-language variants: retain every original card and its
# rejection patterns, and add bounded two-condition clauses for ordinary
# spoken paraphrases. These remain reference expressions, not semantic grading.
def spoken(slug, index, *pairs, contradiction=None):
    item=PLANS[slug]["cards"][index]
    positives=[item["pattern"]]
    rejects=[item["reject"]]
    for action,detail in pairs:
        a,b=rf"\b(?:{action})\b",rf"\b(?:{detail})\b"
        positives.append(rf"^(?=.*{a})(?=.*{b}).+")
        rejects.append(rf"(?:^|[.!?;]\s*)(?=[^.!?;]*\b(?:not|never|cannot|can't|no need|skip)\b)(?=[^.!?;]*{a})(?=[^.!?;]*{b})[^.!?;]+")
    if contradiction:
        rejects.append(contradiction)
    item["pattern"]="|".join(f"(?:{p})" for p in positives)
    item["reject"]="|".join(f"(?:{p})" for p in rejects)


spoken("star",0,
       (r"I was in charge of|I was responsible for|I took responsibility for|I owned|my responsibility was",
        r"data sheet|report|presentation|dataset|prototype|schedule|assignment|project|handoff|decision|task"),
       contradiction=r"\b(?:someone else|another teammate|the rest of the team)\s+did\s+(?:all|the entire)\s+(?:of\s+)?(?:the\s+)?(?:work|task|project)\b")
spoken("star",1,
       (r"only had|had about|had just|had a firm|had a tight|had a hard",
        r"hours?|days?|afternoons?|deadline|minutes?|time limit|before submission|left before"),
       (r"left before|was due|due date was|had to submit by",
        r"hours?|days?|afternoons?|minutes?|tomorrow|deadline|submission"))
spoken("star",2,
       (r"could either|had two options|one option was|one alternative was",
        r"or|instead|another option|other alternative"),
       (r"compared|considered|weighed|tested",r"both versions|both plans|both methods|two routes|two approaches|one option against the other"))
spoken("star",3,
       (r"went with|opted for|picked|settled on|chose",
        r"at the cost of|trade-off|downside|accepted the risk|less representative|longer wait|higher effort|lower accuracy|extra cost"))
spoken("star",5,
       (r"checked|compared|verified|tested|reviewed",r"marking guide|rubric|submission requirements|expected requirements|test output|test results"))
spoken("star",6,(r"next time|next attempt|on another attempt|if I repeated",r"I'd|I’ll|I'll|would|plan to|will"))

spoken("conflict",0,
       (r"we both wanted|our common aim was|our shared aim was|we both agreed",
        r"assignment|report|group project|deliverable|submission|project deadline"))
spoken("conflict",1,
       (r"disagreed|disagreement|different views|disputed|one of us wanted",
        r"format|slides|written report|timeline|scope|schedule|method|priority"))
spoken("conflict",2,
       (r"asked|heard out|listened to|invited|clarified",
        r"what was making the other plan difficult|what made the option difficult|teammate's concern|teammate's worries|what their concern was|reason for their proposal"))
spoken("conflict",3,
       (r"tried both|tested both|ran both|compared|measured",
        r"same dataset|same data|common test|how many errors|error counts|same conditions"),
       contradiction=r"\b(?:ignore|ignored|discarded|dismissed)\b.{0,35}\b(?:evidence|test results|measurements)\b")
spoken("conflict",5,(r"wrote down|noted|recorded|documented",r"what we'd decided|what we had decided|our agreed choice|shared notes|agreed next action"))

spoken("caching",0,
       (r"everyone|all callers|all requests|a bunch of requests|a group of requests|many requests",
        r"miss at practically the same time|miss at the same time|miss (?:the )?same expired entry|miss (?:the )?same key|miss at once"),
       contradiction=r"\b(?:every|all)\s+(?:caller|request)s?\b.{0,25}\bcache hit\b")
spoken("caching",2,
       (r"first caller fill|first caller refresh|first request fetch|first request refresh|one caller fetch|one caller fill",
        r"other callers reuse|other requests reuse|other callers wait|shared result|same result"),
       contradiction=r"\b(?:each|every)\s+(?:caller|request)\b.{0,40}\b(?:generate|make|do|start|run|perform)\b.{0,30}\b(?:its own|separate|independent)\s+refresh\b")
spoken("caching",3,(r"random offset|vary|stagger|random variation",r"expiry duration|expiration duration|expiry time|expiration times|ttl"))
spoken("caching",4,
       (r"fine|acceptable|safe|tolerable",r"allowed to be a minute old|allowed to be slightly old|acceptable delay|noncritical product description|public product description.{0,70}allowed to be"),
       (r"only if|only when|if",r"slight delay is safe|slight staleness is safe|slight delay is acceptable|small delay is acceptable"),
       contradiction=r"\b(?:requires?|needs?)\b.{0,35}\b(?:up-to-date|strictly current|strongly consistent|strict freshness|freshness)\b.{0,45}\b(?:always serve|serve|return|use)\b.{0,25}\bstale\b")
spoken("caching",6,
       (r"record|watch|monitor|measure|count|track|compare",r"how many requests reach the database|database traffic|origin traffic|p95 response time|p95 latency|backend query count"))

spoken("bottlenecks",0,
       (r"work out|find|determine|check|identify",r"which endpoint|which route|route is affected|endpoint got slower|tail latency|percentile rose|slower endpoint"))
spoken("bottlenecks",1,
       (r"trace|traces|timing|profile",r"span accounts for most|longest span|slowest span|most of the elapsed time|time spent in a span"))
spoken("bottlenecks",2,
       (r"count|measure|inspect|compare|look at",r"repeated lookups|lookups are made per row|query count grows with|queries per row|number of sql calls"))
spoken("bottlenecks",4,
       (r"run|rerun|repeat|compare|benchmark",r"same request mix|same traffic volume|same request load|equivalent request mix|before and after"))
spoken("bottlenecks",5,
       (r"compare|track|monitor|check|measure",r"error rate|error count|failed requests|failure rate|timeouts"))

spoken("encapsulation",0,
       (r"balance is kept private|balance field is private|balance stays private|keep the balance private|private balance field",
        r"account|method|directly|own methods|controlled state"),
       contradiction=r"\b(?:expose|make|allow|declare)\b.{0,35}\b(?:balance|state)\b.{0,20}\bpublic(?: field)?\b")
spoken("encapsulation",1,(r"must stay|must remain|must be|stays|ensure",r"at or above zero|zero or greater|zero or more|positive or zero|non-negative"),
       contradiction=r"\b(?:let|allow|make)\b.{0,25}\b(?:balance|it|state)\b.{0,20}\b(?:go|become|be)\s+negative\b")
spoken("encapsulation",2,
       (r"reject|check|validate|refuse",r"more money than the available balance|withdrawal exceeds the funds|withdrawal exceeds available funds|amount exceeds the balance|amount greater than the balance|insufficient balance"))
spoken("encapsulation",3,
       (r"leave|leaves|keep|remains|stays|preserve",r"stored amount exactly as it was|balance exactly as it was|stored amount unchanged|previous amount|original balance"),
       contradiction=r"\b(?:then|still|anyway)\b.{0,26}\b(?:deduct|subtract|update|decrement|change)\b.{0,20}\b(?:balance|stored amount)\b|\b(?:deduct|subtract|decrement|change)\b.{0,30}\b(?:balance|stored amount)\b.{0,14}\banyway\b")
spoken("encapsulation",4,contradiction=r"\b(?:give|expose|return|provide)\s+(?:every caller\s+|all callers\s+|the caller\s+)?(?:a\s+|the\s+)?(?:direct\s+)?(?:writable|mutable)\s+(?:reference|pointer)\b")
spoken("encapsulation",6,
       (r"try withdrawing|test|assert|verify|attempt a withdrawal|attempt withdrawing",r"amount greater than the balance|more money than the available balance|exceeds available funds|withdrawal that exceeds the balance|attempt to overdraw"))

spoken("common-mistakes",0,
       (r"give|start|lead|begin",r"actual answer in the first sentence|direct response to what they asked|direct response to the question|answer in the first sentence|answer first"))
spoken("common-mistakes",1,
       (r"I made|I prepared|I arranged|I drafted|I put together|I organized",r"timetable|schedule|report|checklist|prototype|test plan|group presentation"))
spoken("common-mistakes",2,
       (r"for example|specific example|one instance",r"testing task|task to|assignment|submission date|timetable|deadline|checklist|schedule"))
spoken("common-mistakes",3,
       (r"check|checked|verified|verify|tested|compared|reviewed",r"marking guide|rubric|submission requirements|acceptance criteria|test output|test results"))
spoken("common-mistakes",4,
       (r"unsure|uncertain|not familiar|need more information",r"say so and explain|what I'd examine|what I would examine|explain how to find out|would look up|would investigate"))
spoken("common-mistakes",6,
       (r"ask|clarify|confirm",r"what they mean|what the interviewer means|whether they care about|clarify the intended result|which constraint matters"))

spoken("clear-wording",0,
       (r"I prepared|I made|I drafted|I put together|I arranged|I organized",r"handoff sheet|checklist|report|schedule|prototype|presentation|timetable"))
spoken("clear-wording",1,
       (r"name|specify|describe|identify|include",r"checklist I wrote|handoff sheet|checklist|field|specific task|module|report"))
spoken("clear-wording",2,
       (r"check|checked|verified|verify|tested|reviewed|compared",r"marking guide|rubric|submission requirements|original test output|test output|test results"))
spoken("clear-wording",3,
       (r"only quote|only give|only state|only report|only use",r"if I've measured them|if I measured them|if they were measured|when measured|numbers if|figures if|measurements"),
       contradiction=r"\b(?:made up|making up|invented|fabricated)\b.{0,35}\b(?:percentage|number|figure|metric|measurement)s?\b")
spoken("clear-wording",5,
       (r"my responsibility was|I was in charge of|I owned|I was responsible for|I handled",
        r"gathering the missing dates|collecting requirements|collecting data|handoff|report|checklist|task|project|assignment"))
spoken("clear-wording",6,
       (r"so|result was|after using|using it|we used it",r"all handoff fields were completed|all fields were completed|completed before leaving|handoff was complete|fewer incomplete fields"))

spoken("improve-your-answer",0,
       (r"pick|choose|focus on|the feedback showed|feedback said|feedback pointed out",
        r"left out the result|missing result|left out the example|missing evidence|left out the trade-off|missing detail|left out a detail|weak example"))
spoken("improve-your-answer",1,
       (r"add|include|explain|rewrite|revise|describe",r"decision I actually made|why the time constraint mattered|actual decision|specific decision|actual contribution|reason for the decision|concrete action"))
spoken("improve-your-answer",2,
       (r"say|repeat|speak|record|practice|practise|rehearse",r"same question out loud|same answer out loud|same question aloud|same question again|spoken answer again"))
spoken("improve-your-answer",3,
       (r"compare|check|put|review",r"both transcripts side by side|two versions side by side|two attempts side by side|first and second answers|both versions"))
spoken("improve-your-answer",5,
       (r"read|confirm|verify|check|review",r"new answer against the original feedback|missing detail is now included|missing detail is covered|revised answer against feedback|original feedback"))
spoken("improve-your-answer",6,
       (r"pick|choose|focus on|select",r"just one further gap|one further gap|one next improvement|one remaining weakness|one next step|single specific improvement"))

# Two precise context-specific negations are valid positive concepts. All
# unrelated negations, including negated actions, still fail the evaluator.
PLANS["caching"]["cards"][3]["allow_negation"]=r"\b(?:different|separate|multiple)\s+keys\s+don't\s+all\s+expire\s+(?:together|at the same time)\b"
spoken("improve-your-answer",0,
       (r"pick|choose|focus on|review|the feedback showed|feedback said",
        r"my example didn't explain the trade-off|I didn't explain the trade-off|my answer didn't include the result"))
PLANS["improve-your-answer"]["cards"][0]["allow_negation"]=r"\b(?:my example|I|my answer)\s+didn't\s+(?:explain the trade-off|include the result)\b"

# New editorial practice plans; historical article specs above remain unchanged.
from app.modules.evaluation.article_reference_editorial import register as register_editorial
register_editorial(plan, card)
