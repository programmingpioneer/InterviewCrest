"""Conservative extended references for civil, product and sales interview workflows.
Explicit reference-point coverage, not certification or semantic assessment.
"""
RULES, CASES = {}, []

def add(role,index,variant,outline,a,b,wrong):
    key=role,index,variant
    assert key not in RULES
    checks=[]
    for label,pattern,example,*reject in (a,b):
        c={"label":label,"pattern":pattern}
        if reject: c["reject"]=reject[0]
        checks.append(c)
    RULES[key]={"checks":checks,"outline":outline}
    CASES.extend([(key,a[2]+". "+b[2]+".",[0,1]),(key,a[2]+".",[0]),
                  (key,b[2]+".",[1]),(key,wrong+".",[]),(key,"I would not "+a[2]+".",[])])

C="civil-engineer"
add(C,3,"core","Hold unverified materials pending verification; check traceable delivery records against specification.",
 ("Holds unverified materials",r"\b(?:hold|quarantine|segregate|isolate) (?:the )?(?:unverified|questionable|affected|undocumented) (?:materials?|batch|delivery)\b","Hold unverified materials",r"\b(?:use|install|accept) (?:the )?(?:unverified|undocumented) materials\b"),
 ("Checks delivery records against specification",r"\b(?:check|compare|review|reconcile) (?:the )?(?:delivery|test|batch|inspection) (?:records?|certificates?|reports?) (?:against|with) (?:the )?(?:approved )?specification\b","Compare delivery records against the approved specification"),
 "Accept the undocumented materials based on appearance")
add(C,4,"core","Identify affected interfaces with the other trade; obtain documented review before proceeding.",
 ("Coordinates affected interfaces",r"\b(?:review|map|check|identify) (?:the )?(?:affected )?(?:interfaces?|dependencies) (?:with|between) (?:the )?(?:affected|other) (?:trades?|teams?)\b","Review affected interfaces with the other trade"),
 ("Obtains documented approval",r"\b(?:obtain|request|seek) (?:a )?(?:formal|documented|written) (?:approval|review|authorization) (?:before|prior to) (?:proceeding|implementation|work)\b","Obtain written approval before proceeding"),
 "Let every trade adopt the change independently")
add(C,5,"core","Create a traceable defect record with location/evidence; verify corrective work against acceptance criteria.",
 ("Records location with evidence",r"\b(?:record|document|capture) (?:the )?(?:defect|item) (?:location|reference) (?:and|with) (?:photos?|evidence|measurements?)\b","Record the defect location with photos"),
 ("Verifies corrective work",r"\b(?:verify|inspect|check) (?:the )?(?:corrective|repaired|rectified) work (?:against|with) (?:the )?acceptance criteria\b","Verify corrective work against the acceptance criteria",r"\bclose (?:the )?(?:defect|item) without (?:verification|inspection)\b"),
 "Close the defect without verification")
add(C,6,"core","Review controlling schedule dependencies; coordinate a revised sequence with the affected team.",
 ("Assesses schedule constraints",r"\b(?:review|check|analyse|analyze|assess) (?:the )?(?:critical path|controlling activities|schedule dependencies) (?:and|with) (?:the )?(?:dependencies|available float|affected activities|float)\b","Review the critical path and available float"),
 ("Coordinates revised sequence",r"\b(?:agree|coordinate|review|discuss) (?:a |the )?revised (?:sequence|schedule) with (?:the )?(?:affected )?(?:team|trades?|contractors?)\b","Agree a revised sequence with the affected team"),
 "Move the completion date automatically by the delay duration")
add(C,0,"partial","Document observed discrepancy and location; record approved drawing/specification reference.",
 ("Records site discrepancy",r"\b(?:document|record|photograph) (?:the )?(?:actual )?(?:site condition|discrepancy) (?:and|at|with) (?:its |the )?(?:location|coordinates|grid reference)\b","Document the actual site condition and its location"),
 ("Records reviewed reference",r"\b(?:record|note|identify|cite) (?:the )?(?:approved|reviewed|current) (?:drawing|specification) (?:number|reference|revision)\b","Record the approved drawing reference"),
 "Describe the problem verbally and continue the activity")
add(C,0,"strong","Check the formal change/review record and authorized decision; confirm current approved revision issued for implementation.",
 ("Checks authorized review record",r"\b(?:check|verify|confirm|review) (?:the )?(?:formal )?(?:change|review|RFI|approval) (?:record|request|log) (?:for|with) (?:the )?(?:authorized|responsible|assigned) (?:reviewer|engineer|approver)\b","Check the change record for the authorized reviewer"),
 ("Confirms revision issued",r"\b(?:confirm|verify|check) (?:the )?(?:current|latest|approved) (?:drawing|design|document) revision (?:is|was) (?:issued|released|approved) for (?:work|implementation|construction)\b","Confirm the current drawing revision is issued for implementation"),
 "Treat a verbal comment as final approval")
add(C,1,"partial","Identify sequence constraints; agree separate access windows with affected parties.",
 ("Identifies sequencing constraints",r"\b(?:identify|review|check|map) (?:the )?(?:access|activity|work) (?:constraints|dependencies) (?:and|with) (?:the )?(?:required )?(?:sequence|predecessors|time windows?)\b","Identify access constraints and time windows"),
 ("Coordinates access windows",r"\b(?:agree|allocate|coordinate|schedule) (?:separate|agreed|non-overlapping) (?:access )?(?:slots|time windows?|work periods?) (?:with|for) (?:the )?(?:affected )?(?:trades|teams|contractors)\b","Agree separate access time windows with the affected trades"),
 "Allow both activities to use the same access at the same time")
add(C,1,"strong","Record recurrence against access plan; coordinate updated allocation with affected parties.",
 ("Records recurring conflict",r"\b(?:document|record|review) (?:the )?(?:recurring|renewed|repeated) (?:access )?conflict (?:against|with|in) (?:the )?(?:agreed )?(?:access plan|schedule|log)\b","Record the repeated conflict against the agreed access plan"),
 ("Coordinates updated access",r"\b(?:agree|coordinate|reallocate|reschedule) (?:a |the )?(?:revised|new|updated) access (?:slots?|window|schedule|plan) with (?:the )?(?:affected )?(?:trades|teams|contractors)\b","Coordinate revised access slots with the affected trades"),
 "Use the same conflicted plan and hope the issue disappears")
add(C,2,"partial","Check approved inspection criteria and traceable inspection/test evidence.",
 ("Checks work item criteria",r"\b(?:check|review|confirm|verify) (?:the )?(?:approved )?(?:acceptance criteria|inspection plan|specification) (?:for|against) (?:the )?(?:specific )?(?:work item|completed work|installation|item)\b","Check approved acceptance criteria for the work item"),
 ("Checks test evidence",r"\b(?:check|review|verify|compare) (?:the )?(?:inspection|test|measurement) (?:results?|records?|reports?) (?:with|against|for) (?:the )?(?:approved )?(?:acceptance criteria|work item|specification|item reference)\b","Review test results against the approved acceptance criteria"),
 "Rely on how finished the item looks")
add(C,2,"strong","Record failed criterion and item reference; track correction and reinspection.",
 ("Records traceable nonconformance",r"\b(?:record|document|log) (?:the )?(?:failed|unmet) (?:criterion|criteria|requirement) (?:and|with) (?:the )?(?:item )?(?:location|reference|evidence)\b","Record the failed criterion and item location"),
 ("Tracks correction and reinspection",r"\b(?:track|assign|record|document) (?:the )?corrective action (?:and|with) (?:required )?(?:reinspection|verification|follow-up inspection)\b","Track corrective action and reinspection"),
 "Mark the inspection as passed and discard failed record")
add(C,3,"partial","Hold affected batch and log missing documentation with responsible reviewer.",
 ("Stops use of affected batch",r"\b(?:hold|quarantine|isolate|segregate) (?:the )?(?:affected|undocumented|unverified|questionable) (?:batch|materials?|delivery)\b","Quarantine the affected batch",r"\b(?:use|install|accept) (?:the )?(?:unverified|undocumented) materials\b"),
 ("Logs missing documentation",r"\b(?:log|record|document|report) (?:the )?missing (?:test|delivery|batch) (?:document|certificate|record|report)(?:s|ation)? (?:for|with) (?:the )?(?:responsible|assigned|authorized) (?:reviewer|engineer|team)\b","Log missing test documentation for the responsible reviewer"),
 "Install the undocumented materials immediately")
add(C,3,"strong","Verify traceable batch records against criteria; obtain documented disposition from responsible reviewer.",
 ("Verifies batch evidence",r"\b(?:check|verify|compare|review) (?:the )?(?:batch|material|delivery) (?:records?|certificates?|reports?) (?:against|with) (?:the )?(?:approved )?(?:criteria|specification)\b","Verify batch records against the approved criteria"),
 ("Records disposition",r"\b(?:obtain|record|confirm|verify) (?:the )?(?:written|documented|formal) (?:disposition|approval|decision) from (?:the )?(?:responsible|authorized|assigned) (?:reviewer|engineer|approver)\b","Obtain documented disposition from the responsible reviewer"),
 "Accept the batch once someone says the paperwork should arrive")
add(C,4,"partial","Check affected interfaces and whether approved revision covers proposed work.",
 ("Checks interface assumption",r"\b(?:check|verify|review|confirm) (?:the )?(?:affected|shared|adjacent) (?:interface|dependency|interfaces|dependencies) (?:with|between) (?:the )?(?:other|affected) (?:trade|trades|team|teams)\b","Check the shared interface with the affected trade"),
 ("Checks revision scope",r"\b(?:confirm|verify|check) (?:that )?(?:the )?(?:approved|reviewed|current) (?:drawing|design) revision (?:covers|includes|matches) (?:the )?(?:proposed|changed|affected) work\b","Confirm the reviewed design revision covers the proposed work"),
 "Assume every other trade can adapt automatically")
add(C,4,"strong","Weigh schedule/interface disruption against alternative; refer revised proposal for documented approval.",
 ("Compares sequencing trade-offs",r"\b(?:compare|assess|weigh) (?:the )?(?:sequence|schedule|access|interface) (?:impact|disruption|constraints) (?:against|with) (?:the )?(?:alternative|other|revised) (?:options|sequence|approach|layout)\b","Compare schedule impact against the alternative sequence"),
 ("Returns change for review",r"\b(?:submit|refer|return) (?:the )?(?:changed|revised|alternative) (?:proposal|design|approach) for (?:formal|documented|written) (?:review|approval)\b","Submit the revised proposal for formal review"),
 "Choose the fastest option and bypass documented approvals")

P="product-manager"
add(P,3,"core","Compare requests with underlying research and define measurable desired outcome and trade-off.",
 ("Compares requests against research",r"\b(?:compare|review|validate|assess) (?:the )?(?:feature requests?|requested feature|popular feature) (?:against|with) (?:the )?(?:research findings|user research|problem evidence|customer evidence)\b","Compare feature requests against user research"),
 ("Defines outcome and trade-off",r"\b(?:define|agree|clarify|identify) (?:the |a )?(?:measurable|desired|target) (?:user )?outcome (?:and|with) (?:the )?(?:prioritization|delivery|resource) trade[- ]off\b","Define a measurable user outcome and prioritization trade-off"),
 "Ship the popular feature based on votes alone")
add(P,4,"core","Weigh conversion against support burden; diagnose the ticket increase by cohort or type.",
 ("Weighs conversion against guardrail",r"\b(?:compare|weigh|evaluate|assess) (?:the )?conversion (?:gain|lift|change|improvement) (?:against|with) (?:the )?(?:support ticket|ticket volume|support cost|support burden|customer impact)(?: (?:increase|change|threshold|guardrail))?\b","Compare conversion lift against the support ticket increase"),
 ("Segments ticket increase",r"\b(?:segment|break down|analyse|analyze|investigate|review) (?:the )?(?:support tickets|ticket increase|ticket volume) by (?:user )?(?:segment|cohort|category|issue type)\b","Segment the support tickets by user cohort"),
 "Roll out immediately because conversion improved")
add(P,5,"core","Explain scope rationale and impact; align revised acceptance criteria with engineering and stakeholders.",
 ("Communicates rationale and impact",r"\b(?:explain|communicate|state|document) (?:the )?(?:scope change|changed scope|scope decision) (?:and|with) (?:the |its )?(?:rationale|reason|impact|constraints)\b","Explain the scope change and its rationale"),
 ("Aligns acceptance criteria",r"\b(?:update|agree|document|align|review) (?:the )?(?:revised|changed|new) acceptance criteria with (?:the )?(?:engineering|stakeholders|stakeholder|teams?)\b","Agree revised acceptance criteria with engineering"),
 "Make the change without telling engineering")
add(P,6,"core","Compare post-release outcomes with baseline; review feedback to decide next actions.",
 ("Compares outcomes against baseline",r"\b(?:compare|evaluate|measure|assess) (?:the )?(?:post-release|first-month|release) (?:metrics|outcomes|results|performance) (?:against|with) (?:the )?(?:pre-release )?(?:baseline|target)\b","Compare post-release outcomes against the baseline"),
 ("Uses feedback for next action",r"\b(?:review|analyse|analyze|consider) (?:the )?(?:user|customer|support) feedback (?:to|before) (?:identify|prioritize|decide|choose) (?:the )?(?:next|follow-up) (?:actions?|improvements?|changes?)\b","Review customer feedback to identify follow-up actions"),
 "Count shipped features and call the release a success")
add(P,0,"partial","Find meaningful onboarding funnel drop-off; inspect the affected cohort or segment.",
 ("Locates funnel drop",r"\b(?:identify|find|inspect|check|locate) (?:the )?(?:largest|biggest|highest|most significant) (?:onboarding )?(?:drop[- ]?off|conversion drop) (?:between|across|at) (?:the )?(?:onboarding )?steps?\b","Identify the largest drop-off between onboarding steps"),
 ("Reviews affected segment",r"\b(?:segment|break down|compare|review) (?:the )?(?:drop[- ]?off|funnel|completion rate|onboarding results) by (?:user|device|channel|cohort|platform|segment)\b","Segment the drop-off by device"),
 "Start at a random screen without looking at the funnel")
add(P,0,"strong","Check instrumentation; use affected users' interviews or observed sessions to validate the problem.",
 ("Validates measurement",r"\b(?:verify|check|validate|audit) (?:the )?(?:onboarding|funnel|conversion) (?:event tracking|instrumentation|event definitions|tracking) (?:against|with|for) (?:the )?(?:actual )?(?:user actions|expected events|session logs|event logs|broken events)\b","Verify onboarding event tracking against actual user actions"),
 ("Corroborates through research",r"\b(?:interview|observe|survey|test with) (?:the )?(?:affected|drop[- ]?off|struggling) (?:users|customers|cohort) (?:to|about) (?:understand|identify|validate|confirm|their)\b[^.!?]{3,70}","Interview affected users to understand the obstacle"),
 "Trust the chart and infer the reason without research")
add(P,1,"partial","Compare user impact against engineering effort and state estimate assumptions.",
 ("Compares impact and effort",r"\b(?:compare|estimate|assess|score|evaluate) (?:the )?(?:user|customer|business) (?:impact|value|outcome) (?:and|against|relative to) (?:the )?(?:engineering|development|delivery) (?:effort|cost|complexity)\b","Compare user impact against engineering effort"),
 ("Documents assumptions",r"\b(?:document|state|record|validate|identify) (?:the )?(?:evidence|estimation|prioritization) assumptions (?:for|behind) (?:both|the two) (?:features?|options?|alternatives?)\b","Document estimation assumptions for both features"),
 "Choose the feature requested by the loudest executive")
add(P,1,"strong","Explain opportunity cost of deferring other feature and uncertainty behind estimates.",
 ("Explains opportunity cost",r"\b(?:explain|state|describe|communicate|highlight) (?:the )?opportunity cost of (?:deferring|delaying|postponing|dropping) (?:the )?(?:other|second|lower-priority) (?:feature|option)\b","Explain the opportunity cost of deferring the other feature"),
 ("Explains estimate uncertainty",r"\b(?:state|explain|communicate|describe) (?:the )?uncertainty (?:in|behind|around) (?:the )?(?:impact|effort|value|delivery) estimates\b","State uncertainty behind the impact estimates"),
 "Promise both features without mentioning engineering constraints")
add(P,2,"partial","Define a measurable onboarding success metric and compare controlled or comparable groups.",
 ("Defines measurable outcome",r"\b(?:measure|track|use|choose|define) (?:the )?(?:onboarding )?(?:completion rate|activation rate|successful completion rate) (?:as|for) (?:the )?(?:primary|main|key|success) (?:metric|measure|indicator)\b","Track onboarding completion rate as the primary metric"),
 ("Compares experiment and control",r"\b(?:compare|measure|evaluate) (?:the )?(?:experiment|test|treatment) (?:group|cohort|results) (?:against|with) (?:the )?(?:control|baseline) (?:group|cohort|results)\b","Compare experiment group against the control group"),
 "Count how many team meetings happened during experiment")
add(P,2,"strong","Define a quality guardrail threshold and pause or review rollout if breached.",
 ("Defines guardrail threshold",r"\b(?:set|define|agree|predefine) (?:a |the )?(?:maximum|acceptable|agreed) (?:error rate|support ticket rate|support volume|churn rate|complaint rate) (?:threshold|limit|guardrail)\b","Set a maximum support ticket rate threshold"),
 ("Acts on breached guardrail",r"\b(?:pause|delay|stop|revisit|review) (?:the )?rollout (?:if|when) (?:the )?(?:agreed )?(?:guardrail|threshold|limit) (?:is )?(?:breached|exceeded|violated)\b","Pause the rollout if the guardrail is breached"),
 "Ignore support problems as long as conversion rises")
add(P,3,"partial","Clarify observed user problem through research; compare requested feature against desired outcome.",
 ("Reviews underlying need",r"\b(?:review|validate|investigate|clarify) (?:the )?(?:underlying|observed|actual) user (?:problem|need) (?:with|through|using) (?:the )?(?:research|interviews|observations|data|evidence)\b","Review underlying user problem with research"),
 ("Compares feature to user outcome",r"\b(?:compare|assess|evaluate) (?:the )?(?:requested|proposed|popular) feature (?:against|with) (?:the )?(?:desired|target|measurable) (?:user )?outcome\b","Compare the requested feature against desired user outcome"),
 "Start building before reviewing user research")
add(P,3,"strong","Test a focused problem-led hypothesis with target users; measure task outcome against baseline.",
 ("Tests problem-led hypothesis",r"\b(?:test|validate|trial|evaluate) (?:a |the )?(?:focused|problem-led|small) (?:prototype|hypothesis|experiment) with (?:the )?(?:affected|target|representative) (?:users|cohort)\b","Test a focused prototype with affected users"),
 ("Compares measured outcome",r"\b(?:compare|measure|evaluate) (?:the )?(?:user )?(?:task completion|success rate|outcome|completion rate) (?:against|with) (?:the )?(?:(?:existing|current|pre-test) )?baseline\b","Compare task completion against the pre-test baseline"),
 "Measure feature request votes as the sole outcome")
add(P,4,"partial","Verify conversion and support metric definitions; confirm test and comparison groups are comparable.",
 ("Checks metric definitions",r"\b(?:check|verify|validate|review) (?:the )?conversion (?:and|alongside) (?:support ticket|ticket) (?:definitions|tracking|instrumentation|event definitions)\b","Verify conversion and support ticket definitions"),
 ("Checks experiment groups",r"\b(?:check|verify|confirm|review) (?:the )?(?:control|experiment|test) (?:and|versus) (?:treatment|comparison|control|test) (?:groups|cohorts|time windows?)\b","Check the control and treatment groups"),
 "Assume the increased tickets were caused by experiment")
add(P,4,"strong","Weigh conversion gain against support/customer burden; adjust or pause if agreed guardrail exceeded.",
 ("Compares benefit to customer cost",r"\b(?:weigh|compare|assess|evaluate) (?:the )?conversion (?:gain|lift|benefit) (?:against|with) (?:the )?(?:customer impact|support cost|ticket burden|support burden)\b","Weigh conversion gain against the support burden"),
 ("Adjusts on breached guardrail",r"\b(?:pause|adjust|redesign|revisit|stop) (?:the )?(?:rollout|experiment|release) (?:if|when) (?:the )?(?:agreed )?(?:customer )?guardrail (?:is )?(?:breached|exceeded|violated)\b","Pause rollout if the customer guardrail is exceeded"),
 "Increase the traffic regardless of support problems")

S="sales-executive"
add(S,3,"core","Clarify business need and decision process; agree next step without inventing urgency.",
 ("Clarifies need and decision process",r"\b(?:ask about|clarify|understand|confirm|identify) (?:the )?(?:customer's|buyer's|customer|buyer) (?:business )?need (?:and|alongside) (?:the )?(?:decision process|approval process|decision criteria)\b","Clarify customer business need and decision process"),
 ("Agrees a useful next step",r"\b(?:agree|confirm|schedule|set) (?:a |the )?(?:mutual|realistic|specific|clear) next (?:step|action|meeting) with (?:the )?(?:customer|buyer|prospect)\b","Agree a specific next step with the customer"),
 "Create false deadline and push for a signature")
add(S,4,"core","Clarify price/value comparison; use verified outcome that addresses the buyer's priorities.",
 ("Clarifies comparison criteria",r"\b(?:ask|clarify|confirm|understand) (?:which|what) (?:price|value|cost|business|decision) (?:factors|criteria|dimensions) (?:matter|are important) (?:most )?to (?:the )?(?:buyer|customer|prospect)\b","Ask which price factors matter to the buyer"),
 ("Explains verified relevant value",r"\b(?:show|share|explain|compare|present) (?:a |the )?(?:verified|documented|measured|relevant) (?:customer )?(?:outcome|benefit|case study|result) (?:against|relative to|for) (?:the )?(?:buyer's|customer's|buyer|customer) (?:need|goal|criteria|priority)\b","Share a verified customer outcome for the buyer goal"),
 "Promise a guaranteed return and insult the competitor")
add(S,5,"core","Review adoption and outcomes against agreed goals; identify risks and mutually agreed renewal action.",
 ("Reviews outcomes against goals",r"\b(?:review|compare|assess|check) (?:the )?(?:customer )?(?:adoption|usage|outcomes|results) (?:against|with) (?:the )?(?:agreed|customer|original) (?:goals|success criteria|objectives)\b","Review customer adoption against the agreed goals"),
 ("Identifies risk and action",r"\b(?:identify|review|document|discuss) (?:the )?renewal (?:risks|concerns|blockers) (?:and|with) (?:a |the )?(?:mutual|agreed|specific) (?:action plan|next step|renewal plan)\b","Identify renewal risks and a mutual action plan"),
 "Send an invoice without reviewing customer outcomes")
add(S,6,"core","Measure qualified responses and conversion; compare revised outreach against a comparable baseline.",
 ("Measures response and conversion",r"\b(?:track|measure|compare|review|analyse|analyze) (?:the )?(?:qualified response rate|positive response rate|response quality) (?:and|alongside) (?:the )?(?:stage[- ]to[- ]stage|meeting|pipeline|qualified lead) conversion\b","Track response quality and stage-to-stage conversion"),
 ("Tests against baseline",r"\b(?:compare|test|evaluate|measure) (?:the )?(?:revised|new|changed) outreach (?:against|with) (?:a |the )?(?:comparable|previous|established) baseline\b","Compare revised outreach against the previous baseline"),
 "Count messages sent and ignore whether anyone replies")
add(S,0,"partial","Clarify whether the objection relates to price, value or timing; ask which buyer criteria matter.",
 ("Clarifies objection category",r"\b(?:ask|clarify|confirm|understand) (?:whether|if) (?:the )?(?:objection|concern) (?:is|relates) (?:to )?(?:price|value|timing) or (?:price|value|timing|budget|fit|a different need)\b","Ask whether the objection is price or value"),
 ("Asks decision criteria",r"\b(?:ask|clarify|confirm|understand) (?:which|what) (?:decision|evaluation|buying) criteria (?:matter|are important) (?:most )?to (?:the )?(?:buyer|customer|prospect)\b","Ask which decision criteria matter to the buyer"),
 "Offer a discount immediately without understanding concern")
add(S,0,"strong","Link a verified outcome to the buyer goal; explain conditions/limitations behind evidence.",
 ("Links verified outcome to goal",r"\b(?:link|connect|relate|compare) (?:the |a )?(?:verified|documented|measured) (?:customer )?(?:outcome|result|benefit) (?:to|with|against) (?:the )?(?:buyer's|buyer|customer's|customer) (?:goal|need|priority|objective)\b","Connect the documented customer outcome to the buyer goal"),
 ("Clarifies limitations",r"\b(?:explain|state|describe|clarify|mention) (?:the )?(?:conditions|limitations|assumptions|context) (?:of|behind|for) (?:the )?(?:customer example|case study|customer result|outcome|evidence)\b","Explain the limitations of the customer example"),
 "Guarantee that the buyer will achieve same results")
add(S,1,"partial","Confirm a clear business need and identify decision stakeholders and process.",
 ("Confirms business need",r"\b(?:confirm|clarify|identify|verify|understand) (?:a |the )?(?:specific|real|clear|documented|actual) (?:customer )?(?:business need|buyer need|business problem|use case)\b","Confirm a specific business need"),
 ("Identifies decision stakeholders and process",r"\b(?:identify|confirm|clarify|map|understand) (?:the )?(?:decision[- ]makers?|economic buyer|decision authority|stakeholders) (?:and|with) (?:the )?(?:approval|decision|buying) process\b","Identify the decision makers and approval process"),
 "Treat every website visitor as a qualified opportunity")
add(S,1,"strong","Agree concrete next meeting or action with buyer; confirm action owner and timing.",
 ("Sets agreed action",r"\b(?:agree|schedule|confirm|set) (?:a |the )?(?:specific|mutual|joint|concrete) (?:next meeting|next action|next step|review) with (?:the )?(?:buyer|customer|prospect)\b","Schedule a specific next meeting with the buyer"),
 ("Confirms timing and ownership",r"\b(?:confirm|agree|record|define|set) (?:the )?(?:action|meeting|next step) (?:owner|ownership) (?:and|with) (?:the )?(?:date|deadline|timing|due date)\b","Confirm the next step owner and date"),
 "Ask for commitment by an arbitrary deadline")
add(S,2,"partial","Ask what is blocking the decision and whether priorities, stakeholders or timing changed.",
 ("Asks decision blockers",r"\b(?:ask about|clarify|identify|understand|confirm) (?:the )?(?:specific|remaining|current|actual) (?:decision blockers?|buying blockers?|approval obstacles?)\b","Ask about the specific decision blockers"),
 ("Checks changed priorities",r"\b(?:ask|check|confirm|clarify) (?:whether|if) (?:the )?(?:buyer|customer|decision) (?:priorities|stakeholders|criteria|timing|process) (?:have|has) changed\b","Ask whether buyer priorities have changed"),
 "Repeat same sales pitch without asking what changed")
add(S,2,"strong","Agree next action linked to buyer's blocker; confirm owner and timing.",
 ("Connects action to blocker",r"\b(?:agree|propose|confirm|define) (?:a |the )?(?:specific|useful|mutual) next (?:step|action) (?:to address|that addresses|linked to) (?:the )?(?:buyer's|buyer|customer's|customer) (?:blocker|goal|concern)\b","Agree a specific next action to address the buyer blocker"),
 ("Confirms action owner/timing",r"\b(?:confirm|agree|record|set|define) (?:the )?(?:next step|action) (?:owner|ownership) (?:and|with) (?:the )?(?:timing|date|deadline|due date)\b","Confirm next step owner and timing"),
 "Send persistent reminders without agreement")
add(S,3,"partial","Ask business need and clarify buying timeline and approval process.",
 ("Qualifies business need",r"\b(?:clarify|ask about|confirm|identify|understand) (?:the )?(?:customer|buyer|customer's|buyer's) (?:business need|business problem|desired outcome|use case)\b","Clarify the customer business need"),
 ("Checks timeline and decision process",r"\b(?:ask about|clarify|confirm|understand|identify) (?:the )?(?:buying|decision) timeline (?:and|with) (?:the )?(?:approval|decision|buying) process\b","Clarify buying timeline and decision process"),
 "Make up urgency to accelerate sale")
add(S,3,"strong","Verify the buyer decision process and whether agreed next step actually occurred.",
 ("Verifies decision process",r"\b(?:verify|confirm|validate|review) (?:the )?(?:decision|approval|buying) process with (?:the )?(?:buyer|customer|decision maker)\b","Verify decision process with the buyer"),
 ("Checks completed commitment",r"\b(?:check|confirm|verify|track) (?:whether|if|that) (?:the )?(?:agreed|mutual|scheduled) (?:next step|action|meeting) (?:occurred|happened|was completed|was attended|took place)\b","Check whether the agreed next step was completed"),
 "Assume customer is ready after proposal sent")
add(S,4,"partial","Check comparison scope and which outcomes/needs matter to buyer.",
 ("Checks comparison scope",r"\b(?:check|confirm|clarify|verify|compare) (?:whether|that|which) (?:the )?(?:prices|offers|products|proposals) (?:include|cover|compare|reflect) (?:the )?(?:same|similar|equivalent) (?:scope|features|services|terms|deliverables)\b","Check whether the offers include the same scope"),
 ("Clarifies priorities",r"\b(?:clarify|confirm|ask about|understand|identify) (?:the )?(?:buyer|customer|buyer's|customer's) (?:priority|priorities|success criteria|business outcome|needs) (?:before|when) (?:responding|comparing|making a recommendation)\b","Clarify buyer priorities before comparing"),
 "Assume price difference is the only concern")
add(S,4,"strong","Weigh price against evidenced value and fit; adjust proposal as verified constraints change.",
 ("Weighs price against relevant value",r"\b(?:compare|weigh|evaluate|assess) (?:the )?price(?: (?:difference|premium|gap))? (?:against|with) (?:the )?(?:verified|documented|measured|relevant) (?:customer )?(?:value|benefit|outcome|result)\b","Compare price difference against the documented customer benefit"),
 ("Adjusts based on buyer constraints",r"\b(?:adjust|revise|revisit|adapt) (?:the )?proposal (?:if|when) (?:the )?(?:customer|buyer|buyer's|customer's) (?:budget|needs|constraints|priorities) (?:change|changes|are confirmed|are different)\b","Revise the proposal if buyer constraints change"),
 "Guarantee every outcome and discount without considering fit")

# The former keyword-only main questions now have explicit claim checks for Full mode.
add(C,0,"core","Document the site discrepancy against the reviewed drawing; request documented review from the responsible authority before proceeding.",
 ("Documents site discrepancy",r"\b(?:record|document|photograph|log) (?:the )?(?:actual |observed )?(?:site discrepancy|site condition|difference) (?:against|with|and|at) (?:the )?(?:reviewed drawing|approved drawing|location|grid reference|photos|measurements)\b","Document the site discrepancy against the reviewed drawing"),
 ("Seeks formal review before proceeding",r"\b(?:seek|request|obtain|submit for) (?:a )?(?:formal|written|documented) (?:review|approval|clarification) (?:before|prior to) (?:proceeding|continuing|work)\b","Request formal review before proceeding",r"\b(?:proceed|continue) (?:the )?(?:work|activity) without (?:review|approval)\b"),
 "Proceed with work without review")
CASES.append(((C,0,"core"),"Document the site discrepancy against the reviewed drawing. Request formal review before proceeding. Continue work without approval.",[0]))
add(C,1,"core","Review sequencing and access constraints, then agree defined access slots with affected trades.",
 ("Reviews access constraints and sequence",r"\b(?:review|identify|check|map|assess) (?:the )?(?:activity|work|access) (?:constraints|dependencies) (?:and|with) (?:the )?(?:required )?(?:sequence|predecessors|time windows?)\b","Review the access constraints and time windows"),
 ("Coordinates access slots",r"\b(?:agree|coordinate|allocate|schedule) (?:separate|agreed|non-overlapping) (?:access )?(?:slots|time windows?|work periods?) (?:with|for) (?:the )?(?:affected )?(?:teams|trades|contractors)\b","Coordinate separate access slots with affected trades",r"\b(?:double-book|overlap|share) (?:the )?same access slot\b"),
 "Double-book the same access slot and hope teams coordinate")
CASES.append(((C,1,"core"),"Review access constraints and time windows. Coordinate separate access slots with affected trades. Double-book the same access slot.",[0]))
add(C,2,"core","Check approved acceptance criteria, inspect/measure against them and record traceable verification.",
 ("Checks criteria against completed work",r"\b(?:check|review|compare|verify) (?:the )?(?:approved )?(?:acceptance criteria|specification|inspection plan) (?:against|for|with) (?:the )?(?:completed work|work item|installation|item)\b","Check approved acceptance criteria against completed work"),
 ("Records traceable inspection result",r"\b(?:record|document|log|capture) (?:the )?(?:inspection|test|measurement) (?:results?|evidence|readings) (?:with|against|for) (?:the )?(?:item reference|work item|acceptance criteria|specification)\b","Record the inspection results with the item reference",r"\b(?:approve|accept|sign off) (?:the )?(?:item|work) without (?:inspection|evidence|verification|records)\b"),
 "Accept the work without inspection")
CASES.append(((C,2,"core"),"Check approved acceptance criteria against completed work. Record the inspection results with the item reference. Accept the work without verification.",[0]))

add(P,0,"core","Find meaningful funnel drop-off and validate why with affected user evidence.",
 ("Locates funnel drop-off",r"\b(?:identify|find|check|locate|inspect) (?:the )?(?:largest|biggest|highest|most significant) (?:onboarding )?(?:drop[- ]?off|conversion drop) (?:between|across|at) (?:the )?(?:onboarding )?steps?\b","Identify the largest drop-off between onboarding steps"),
 ("Validates problem with user research",r"\b(?:interview|observe|survey|test with) (?:the )?(?:affected|drop[- ]?off|struggling) (?:users|customers|cohort) (?:to|about) (?:understand|identify|validate|confirm|their)\b[^.!?]{3,70}","Interview affected users to identify their obstacle",r"\b(?:ignore|skip|dismiss) (?:all |the )?(?:user research|user interviews|customer feedback)\b"),
 "Skip user interviews and pick the feature I like")
CASES.append(((P,0,"core"),"Identify the largest drop-off between onboarding steps. Interview affected users to identify their obstacle. Ignore user research.",[0]))
add(P,1,"core","Compare expected user impact and engineering effort; explain opportunity cost of choosing one option.",
 ("Compares impact and effort",r"\b(?:compare|estimate|assess|score|evaluate) (?:the )?(?:user|customer|business) (?:impact|value|outcome) (?:and|against|relative to) (?:the )?(?:engineering|development|delivery) (?:effort|cost|complexity)\b","Compare user impact and engineering effort"),
 ("States trade-off/opportunity cost",r"\b(?:explain|state|describe|communicate|highlight) (?:the )?(?:opportunity cost|trade[- ]off) of (?:deferring|delaying|postponing|dropping|choosing) (?:the )?(?:other|second|lower-priority|first) (?:feature|option)\b","Explain opportunity cost of deferring the other feature",r"\b(?:promise|commit to) both features regardless of (?:engineering|capacity|effort)\b"),
 "Promise both features regardless of capacity")
CASES.append(((P,1,"core"),"Compare user impact and engineering effort. Explain opportunity cost of deferring the other feature. Promise both features regardless of capacity.",[0]))
add(P,2,"core","Define a measurable onboarding outcome and check agreed guardrails for adverse effects before rollout.",
 ("Defines measurable success",r"\b(?:measure|track|use|choose|define) (?:the )?(?:onboarding )?(?:completion rate|activation rate|successful completion rate) (?:as|for) (?:the )?(?:primary|main|key|success) (?:metric|measure|indicator)\b","Track onboarding completion rate as the primary metric"),
 ("Checks negative effect guardrail",r"\b(?:check|measure|review|monitor|track) (?:the )?(?:error rate|support ticket rate|support volume|churn rate|complaint rate) (?:against|with) (?:the )?(?:agreed|acceptable|defined) (?:threshold|limit|guardrail)\b","Check support ticket rate against the agreed guardrail",r"\b(?:ignore|dismiss|skip) (?:all |the )?(?:guardrails|support tickets|error rate|adverse effects)\b"),
 "Ignore guardrails and ship whenever conversion rises")
CASES.append(((P,2,"core"),"Track onboarding completion rate as the primary metric. Check support ticket rate against the agreed guardrail. Ignore guardrails.",[0]))

add(S,0,"core","Ask what price/value criteria matter in the buyer decision; link relevant documented value to a specific goal.",
 ("Clarifies decision context",r"\b(?:ask|clarify|confirm|understand) (?:which|what) (?:price|value|cost|business|decision) (?:factors|criteria|dimensions) (?:matter|are important) (?:most )?to (?:the )?(?:buyer|customer|prospect)\b","Ask which decision criteria matter to the buyer"),
 ("Links verified outcome to buyer goal",r"\b(?:link|connect|relate|compare) (?:the |a )?(?:verified|documented|measured) (?:customer )?(?:outcome|result|benefit) (?:to|with|against) (?:the )?(?:buyer's|buyer|customer's|customer) (?:goal|need|priority|objective)\b","Connect a verified customer outcome to the buyer goal",r"\bguarantee (?:the )?(?:same|identical) (?:outcomes?|returns?|results?)\b"),
 "Guarantee identical results and offer discount immediately")
CASES.append(((S,0,"core"),"Ask which decision criteria matter to the buyer. Connect a verified customer outcome to the buyer goal. Guarantee identical results.",[0]))
add(S,1,"core","Qualify by need and decision process; schedule a specific next action for the priority deal.",
 ("Qualifies opportunities by need/process",r"\b(?:confirm|clarify|identify|verify|understand|qualify) (?:the )?(?:customer|buyer|customer's|buyer's) (?:business )?need (?:and|with|alongside) (?:the )?(?:approval process|decision process|buying process|decision criteria)\b","Confirm customer business need and approval process"),
 ("Plans next action with buyer",r"\b(?:agree|schedule|confirm|set) (?:a |the )?(?:specific|mutual|joint|concrete) (?:next meeting|next action|next step|review) with (?:the )?(?:buyer|customer|prospect)\b","Schedule a specific next meeting with the buyer",r"\b(?:pressure|harass) (?:the )?(?:buyer|customer|prospect)\b"),
 "Pressure the prospect to buy without qualification")
CASES.append(((S,1,"core"),"Confirm customer business need and approval process. Schedule a specific next meeting with the buyer. Pressure the prospect.",[0]))
add(S,2,"core","Clarify unresolved demo concerns and agree concrete next action addressing buyer's need or blocker.",
 ("Identifies unresolved demo questions",r"\b(?:ask about|clarify|identify|understand|confirm) (?:the )?(?:remaining|unresolved|specific|current) (?:demo questions?|buyer concerns?|decision blockers?|approval obstacles?)\b","Clarify unresolved demo questions"),
 ("Agrees action on buyer concern",r"\b(?:agree|propose|confirm|define) (?:a |the )?(?:specific|useful|mutual) next (?:step|action) (?:to address|that addresses|linked to) (?:the )?(?:buyer's|buyer|customer's|customer) (?:blocker|goal|concern)\b","Agree a specific next action to address the buyer concern",r"\b(?:send|repeat) (?:the )?(?:same|identical) pitch regardless of (?:concerns|questions|needs)\b"),
 "Repeat the same pitch regardless of concerns")
CASES.append(((S,2,"core"),"Clarify unresolved demo questions. Agree a specific next action to address the buyer concern. Repeat the same pitch regardless of concerns.",[0]))
del C,P,S
# Spoken paraphrases: retain the existing affirmative constructions, and also
# recognize a few concrete action/object/reason formulations. These are bounded
# alternatives, not loose bags of keywords. Explicit contradictions veto credit.
def _spoken(role,index,variant,criterion,pattern,reject=""):
    check=RULES[(role,index,variant)]["checks"][criterion]
    check["pattern"]=f'(?:{check["pattern"]})|(?:{pattern})'
    if reject:
        check["reject"]=f'(?:{check["reject"]})|(?:{reject})' if check.get("reject") else reject

_spoken("civil-engineer",3,"core",0,
        r"\b(?:put|keep|set|place)\b.{0,30}\b(?:shipment|batch|materials?|delivery)\b.{0,28}\b(?:quarantine|aside|on hold|segregated|isolated)\b.{0,55}\b(?:until|pending|while)\b.{0,65}\b(?:paperwork|certificates?|documentation|verification|test results?)\b"
        r"|\b(?:quarantine|hold|segregate|isolate)\b.{0,24}\b(?:batch|shipment|delivery|materials?)\b.{0,28}\b(?:until|pending|while)\b.{0,65}\b(?:paperwork|certificates?|documentation|verification|test results?)\b",
        r"\b(?:release|use|install|accept)\b.{0,32}\b(?:the )?(?:batch|shipment|materials?|delivery)\b.{0,36}\bbefore\b.{0,35}\b(?:paperwork|certificates?|documentation|verification|test results?)\b")
_spoken("civil-engineer",3,"core",1,
        r"\b(?:match|compare|check|reconcile|review)\b.{0,20}\b(?:delivery notes?|batch certificates?|batch records?|delivery records?|test certificates?)\b.{0,45}\b(?:against|with)\b.{0,28}\b(?:material )?specifications?\b")
_spoken("civil-engineer",2,"strong",0,
        r"\b(?:open|raise|create|record|document|log)\b.{0,20}\b(?:nonconformance report|non.conformance report|failed inspection record)\b.{0,30}\b(?:location|item reference|item number)\b.{0,24}\b(?:failed (?:inspection item|criterion|requirement)|unmet requirement)\b")
_spoken("civil-engineer",2,"strong",1,
        r"\b(?:follow|track|monitor|record)\b.{0,20}\b(?:corrective work|corrective action|repairs?)\b.{0,40}\b(?:arrange|require|schedule|track|record)\b.{0,22}\b(?:another inspection|reinspection|repeat inspection|follow.up inspection)\b")

_spoken("product-manager",4,"core",0,
        r"\b(?:weigh|compare|assess|evaluate|look at whether|consider whether)\b.{0,20}\b(?:lift in conversion|conversion (?:lift|gain|improvement|increase))\b.{0,40}\b(?:against|worth|justifies?|versus)\b.{0,20}\b(?:extra burden on support|support burden|support tickets?|increase in support tickets|support workload|customer impact)\b",
        r"\b(?:ignore|disregard|dismiss)\b.{0,26}\b(?:support tickets?|ticket increase|extra support tickets?|support burden)\b|\b(?:launch|roll out)\b.{0,25}\bconversion alone\b")
_spoken("product-manager",4,"core",1,
        r"\b(?:break|group|segment|analy[sz]e|review)\b.{0,22}\b(?:new tickets?|support tickets?|tickets?|ticket increase)\b.{0,14}\b(?:down by|by|into)\b.{0,16}\b(?:issue types?|customer segments?|affected users?|cohorts?|categories)\b")
_spoken("product-manager",2,"strong",0,
        r"\b(?:set|define|agree|specify|predefine)\b.{0,20}\b(?:maximum acceptable|maximum tolerable|acceptable limit|allowed increase)\b.{0,24}\b(?:increase in support tickets?|support ticket increase|support ticket rate|error rate|complaint rate|churn rate)\b")
_spoken("product-manager",2,"strong",1,
        r"\b(?:if|when)\b.{0,15}\b(?:exceed|breach|violate)\b.{0,20}\b(?:limit|threshold|guardrail)\b.{0,40}\b(?:pause|delay|stop|revisit|review)\b.{0,15}\b(?:rollout|launch)\b")

_spoken("sales-executive",3,"core",0,
        r"\b(?:ask|clarify|find out|understand|confirm)\b.{0,25}\b(?:business problem|business need|business goal|business requirement)\b.{0,85}\b(?:purchase decision|decision process|approval process|approves the purchase|makes the decision|decision maker)\b")
_spoken("sales-executive",3,"core",1,
        r"\b(?:agree|schedule|confirm|set)\b.{0,20}\b(?:discovery call|follow.up demo|follow.up meeting|review call|next meeting)\b.{0,20}\bwith\b.{0,14}\b(?:the )?(?:buyer|customer|prospect|them)\b",
        r"\b(?:choose|set|decide|schedule)\b.{0,25}\bnext (?:step|action)\b.{0,20}\bwithout\b.{0,25}\b(?:agreeing|agreement|confirming)\b")
_spoken("sales-executive",1,"strong",0,
        r"\b(?:agree|schedule|confirm|set)\b.{0,20}\b(?:follow.up demo|follow.up call|discovery call|follow.up meeting|review call|next meeting)\b.{0,25}\bwith\b.{0,14}\b(?:the )?(?:buyer|customer|prospect|them)\b")
_spoken("sales-executive",1,"strong",1,
        r"\b(?:set|agree|confirm|schedule)\b.{0,24}\b(?:next (?:Monday|Tuesday|Wednesday|Thursday|Friday|week)|the date|deadline|meeting date|due date)\b.{0,40}\b(?:confirm|agree|record)\b.{0,25}\b(?:responsible|owns|owner|ownership|will send)\b")
