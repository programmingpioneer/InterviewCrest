"""Extended, conservative communication/process reference checks.

These check stated practices, not personality, clinical performance or hiring
suitability. A missed affirmative phrase may be a paraphrase, not a wrong answer.
"""
RULES={}
CASES=[]

def c(label,verb,target,example,reject=""):
    check={"label":label,"pattern":r"\b(?:"+verb+r")\b.{0,80}?\b(?:"+target+r")\b"}
    # A contradictory clause anywhere in the answer invalidates that
    # criterion, even if another clause contains a positive phrase.
    contradiction=(r"\b(?:never|not|cannot|can't)\b[^.!?;]{0,32}"+check["pattern"]
                   +r"|\b(?:skip|ignore|omit)\b[^.!?;]{0,45}\b(?:"+target+r")\b")
    check["reject"]=contradiction+(("|"+reject) if reject else "")
    return check,example

def add(role,i,variant,a,b):
    key=(role,i,variant)
    ac,atext=a
    bc,btext=b
    RULES[key]={"checks":[ac,bc],"outline":ac["label"]+". "+bc["label"]+"."}
    CASES.extend([(key,atext+". "+btext+".",[0,1]),(key,atext+".",[0]),
                  (key,btext+".",[1]),(key,"I would wait and hope everything improves.",[])])
    # Contradict the exact affirmative observation in a later clause.
    import re
    matched=re.search(ac["pattern"],atext,re.I)
    if matched:
        CASES.append((key,atext+". "+btext+". I would not "+matched.group(0)+".",[1]))
    matched=re.search(bc["pattern"],btext,re.I)
    if matched:
        CASES.append((key,atext+". "+btext+". I would not "+matched.group(0)+".",[0]))

S="customer-support"
add(S,0,"partial",
    c("Acknowledge the customer's repeated inconvenience","acknowledge|recognize|apologize for","repeated inconvenience|recurring frustration|disruption to the customer","I would acknowledge the repeated inconvenience"),
    c("Confirm the issue in the customer's own account","summarize|restate|repeat back","reported issue|customer's description|specific problem","I would summarize the reported issue"))
add(S,0,"strong",
    c("Commit to a specific realistic update time","provide|promise|agree on|schedule","next update by|update within|update at","I would provide the next update by noon"),
    c("Explain the next investigative action","explain|communicate|outline","investigation step|next diagnostic step|escalation status","I would explain the next diagnostic step"))
add(S,1,"partial",
    c("Establish which customers or functions are affected","identify|check|count|confirm","affected customers|affected accounts|affected functions|affected users","I would identify the affected customers"),
    c("Determine when reports began or assess their impact","record|compare|check","incident onset|first occurrence|severity and impact|business impact","I would record the incident onset"))
add(S,1,"strong",
    c("Provide reproducible steps and observed behavior","include|document|attach|record","reproduction steps|steps to reproduce|actual behavior","I would document the reproduction steps"),
    c("Provide scope or timestamps with the escalation","include|attach|record|share","affected account count|incident timestamps|error timestamps|scope of impact","I would include the incident timestamps"))
add(S,2,"partial",
    c("Retest the original customer workflow","retest|repeat|verify|run","original workflow|original reproduction steps|reported scenario","I would retest the original workflow"),
    c("Ask the customer to confirm the symptom is resolved","ask|invite|contact","customer to confirm|customer to retest|customer to verify","I would ask the customer to confirm"))
add(S,2,"strong",
    c("Record recurrence evidence against the previous case","link|record|attach|document","reopened ticket|previous ticket|original case|recurrence timestamps","I would document the recurrence timestamps"),
    c("Reopen or escalate the recurring issue with details","reopen|escalate","recurring issue|recurrence case|original ticket|repeated incident","I would reopen the original ticket"))
add(S,3,"core",
    c("Identify the person or team responsible for the next action","identify|assign|name|clarify","case owner|responsible team|assigned agent","I would identify the case owner"),
    c("Give a realistic time for the next update","agree on|provide|set|schedule","next update time|update deadline|time for the next update","I would agree on the next update time"))
add(S,3,"partial",
    c("First acknowledge the unresolved problem","acknowledge|confirm|summarize","unresolved problem|unresolved issue|current status","I would acknowledge the unresolved problem"),
    c("Identify who owns the next action","assign|identify|name|confirm","case owner|responsible team|next action owner","I would identify the next action owner"))
add(S,3,"strong",
    c("Verify the promised update was sent on time","confirm|check|audit|verify","promised update was sent|update delivery time|agreed update deadline","I would verify the promised update was sent"),
    c("Check whether the customer understood the plan","ask|confirm|check","customer understood|customer to confirm the plan|customer's understanding","I would ask whether the customer understood"))
add(S,4,"core",
    c("Collect reproduction steps or the observed behavior","ask for|collect|document|request","reproduction steps|steps to reproduce|actual behavior","I would collect the reproduction steps"),
    c("Collect relevant safe environment or timing details","ask for|collect|record|confirm","browser version|device type|error timestamp|application version","I would collect the browser version",
      r"\b(?:request|ask for|collect)\b.{0,30}\b(?:password|payment card|private key)\b"))
add(S,4,"partial",
    c("Check the environment matches the reported case","compare|verify|confirm|check","customer's environment|browser version|device type|application version","I would compare the customer's environment"),
    c("Check whether the reported steps and conditions match","compare|verify|confirm|check","reported steps|reproduction conditions|original workflow","I would verify the reproduction conditions"))
add(S,4,"strong",
    c("Escalate when the evidence shows persistent or widespread impact","escalate|prioritize","repeated failures|widespread impact|high-impact recurrence","I would escalate repeated failures"),
    c("Use verified evidence before changing the diagnosis","compare|verify|review|collect","reproduction evidence|observed symptoms|incident logs","I would review the observed symptoms"))
add(S,5,"core",
    c("Establish a shared owner and responsibilities","clarify|assign|agree on|confirm","case ownership|responsible team|shared responsibilities","I would clarify case ownership"),
    c("Share facts and coordinate a resolution plan","share|document|summarize","verified evidence|case findings|agreed resolution plan","I would share the verified evidence"))
add(S,6,"core",
    c("Group related verified reports","group|cluster|categorize|link","duplicate tickets|verified reports|related incidents","I would group the verified reports"),
    c("Prioritize issues by recurring impact","measure|rank|compare|track","frequency and impact|recurrence and severity|customer impact|repeat incident rate","I would track recurrence and severity"))

M="medical-officer"
add(M,0,"partial",
    c("Confirm the documented concern and current status","verify|confirm|check|review","documented concern|current status|recorded status","I would verify the documented concern"),
    c("Confirm the outstanding action's owner","confirm|identify|check|clarify","outstanding action owner|responsible team|follow-up responsibility","I would confirm the follow-up responsibility"))
add(M,0,"strong",
    c("Obtain explicit acknowledgement from the receiving team","obtain|request|confirm|record","receiving team's acknowledgement|receiving team acknowledgement|acceptance of responsibility","I would obtain the receiving team's acknowledgement"),
    c("Record the named owner and agreed follow-up time","document|record|enter","named owner|agreed follow-up time|assigned responsibility","I would record the named owner"))
add(M,1,"partial",
    c("Consult the referring and receiving teams","consult|contact|involve|coordinate with","referring and receiving teams|referring team and receiving team|both responsible teams","I would consult the referring and receiving teams"),
    c("Clarify the named responsibility under the local process","clarify|confirm|agree on|identify","referral owner|follow-up responsibility|designated responsible team","I would clarify the referral owner"))
add(M,1,"strong",
    c("Document the assigned owner and outstanding action in the approved record","document|record|enter","assigned owner|agreed responsibility|outstanding action","I would document the assigned owner"),
    c("Confirm receipt and time of handoff with the receiving team","confirm|record|document","handoff time|receipt of the handoff|receiving team's acknowledgement","I would record receipt of the handoff"))
add(M,2,"partial",
    c("Record factual incident details","document|report|record","incident facts|factual chronology|time and circumstances","I would document the incident facts"),
    c("Use the applicable incident reporting process","submit|report|use|follow","incident reporting system|approved reporting process|local incident reporting procedure","I would use the approved reporting process"))
add(M,2,"strong",
    c("Compare handover process measures before and after change","compare|measure|track","before and after|baseline and follow-up|handover completion rate","I would compare baseline and follow-up"),
    c("Review feedback from participating staff","collect|review|obtain","staff feedback|team feedback|handover feedback","I would collect handover feedback"))
add(M,3,"core",
    c("Verify the missing information with its appropriate source","check|verify|confirm","original record|responsible team|documented update","I would verify the original record"),
    c("Document the clarified status or assigned ownership","record|document|enter","clarified status|named follow-up owner|assigned handover responsibility","I would record the clarified status"))
add(M,3,"partial",
    c("First check the available handover record","check|review|inspect","handover record|original status entry|documented update","I would review the handover record"),
    c("Contact the responsible team for clarification","contact|consult|ask","responsible team|record owner|handover author","I would contact the responsible team"))
add(M,3,"strong",
    c("Verify the clarified entry agrees with the source","check|compare|verify","clarified entry against the source|updated record against the source|recorded status against the source","I would compare the updated record against the source"),
    c("Confirm receipt with the responsible receiving team","confirm|obtain|record","receiving team's acknowledgement|receipt of the update|handover acceptance","I would confirm receipt of the update"))
add(M,4,"core",
    c("Check the original records through the approved process","review|compare|verify|check","original records|source records|dated original entries","I would compare the original records"),
    c("Consult the responsible team about the discrepancy","consult|contact|involve","responsible team|authorized record owner|record custodian","I would consult the authorized record owner"))
add(M,4,"partial",
    c("Check whether the records refer to the same entry and date","confirm|compare|check|verify","record identifier|matching identifiers|entry dates|record timestamps","I would verify the record identifier"),
    c("Identify which source is authoritative","check|confirm|identify|verify","authoritative source|original source record|approved record owner","I would identify the authoritative source"))
add(M,4,"strong",
    c("Escalate unresolved uncertainty to the record owner","escalate|refer|communicate","unresolved discrepancy|unresolved uncertainty|conflicting record evidence","I would escalate the unresolved discrepancy"),
    c("Preserve an audit trail and authorized review","preserve|maintain|record|document","correction audit trail|record history|authorized review","I would preserve the correction audit trail"))
add(M,5,"core",
    c("Summarize verified facts and the outstanding operational issue","summarize|present|report","verified facts|confirmed status|outstanding operational issue","I would summarize the verified facts"),
    c("Agree on a responsible owner and next action","agree on|identify|assign|record","responsible owner|next responsible action|agreed follow-up","I would identify the responsible owner"))
add(M,6,"core",
    c("Track a defined handover process measure","define|measure|track|compare","handover completion rate|documented handover completeness|missing information rate","I would track the handover completion rate"),
    c("Collect feedback and monitor unintended effects","collect|monitor|review","staff feedback|unintended effects|implementation feedback","I would review implementation feedback"))

H="general-hr"
add(H,0,"partial",
    c("State personal ownership of a specific task","owned|managed|led|handled|completed","report preparation|customer request|project deliverable|assigned task|data analysis|documentation","I personally owned the report preparation"),
    c("Describe a concrete action personally taken","wrote|created|tested|reviewed|built|changed","report|test results|process checklist|analysis|project plan|documentation","I created a process checklist"))
add(H,0,"strong",
    c("Identify tangible records or work evidence","show|provide|present|share|review","completed report|before and after records|test results|project documentation","I would provide the completed report"),
    c("Compare the outcome against the initial target","compare|measure|check|verify","result against the target|outcome against baseline|completion against deadline","I would compare the result against the target"))
add(H,1,"partial",
    c("Identify a concrete alternative approach","considered|evaluated|explored|compared","alternative process|manual approach|different method|automated alternative","I considered an alternative process"),
    c("Explain a constraint relevant to that alternative","assessed|checked|considered|compared","implementation cost|delivery deadline|resource constraints|available time","I assessed the implementation cost"))
add(H,1,"strong",
    c("Name the benefit of the selected approach","reduced|improved|saved|increased","delivery time|manual effort|report quality|processing time|accuracy","The selected approach reduced manual effort"),
    c("Explain the cost or compromise accepted","accepted|balanced|weighed|considered","added complexity|implementation cost|training effort|higher initial cost","I accepted the added complexity"))
add(H,2,"partial",
    c("Check the outcome against a defined goal","compare|checked|check|verify|verified","outcome against goal|result against the goal|result against target|completion against deadline","I checked the result against the goal"),
    c("Use observable results or stakeholder feedback","collected|collect|review|reviewed|verify","stakeholder feedback|test results|completion records|delivery records","I collected stakeholder feedback"))
add(H,2,"strong",
    c("Identify a specific next improvement","add|introduce|improve|change|automate","review checklist|handoff process|test coverage|progress reporting|manual step","I would add a review checklist"),
    c("Specify how to check the improvement","measure|verify|compare|track","error rate|completion time|rework rate|feedback quality|missed deadlines","I would measure the rework rate"))
add(H,3,"core",
    c("Describe a constructive response to specific feedback","asked|clarified|discussed|requested","specific examples|feedback details|concrete improvement|review comments","I asked for specific examples"),
    c("Act on feedback through a specific revision","changed|revised|improved|updated|implemented","report structure|review process|work procedure|communication plan","I revised the report structure"))
add(H,3,"partial",
    c("First clarify the feedback and examples","ask|clarify|request|review","specific examples|review comments|feedback details","I would request specific examples"),
    c("Identify a concrete next action","plan|identify|agree on|choose","improvement action|revision plan|practice task","I would agree on an improvement action"))
add(H,3,"strong",
    c("Check whether the revised work meets the requested outcome","compare|verify|check","revised work against criteria|revision against feedback|updated work against goal","I would compare the revision against feedback"),
    c("Request follow-up feedback","request|collect|ask for|obtain","follow-up feedback|second review|feedback on the revision","I would request follow-up feedback"))
add(H,4,"core",
    c("Compare deadlines, dependencies and consequences","compare|clarify|assess|check","deadlines and impact|task dependencies|urgency and impact|competing deadlines","I would assess urgency and impact"),
    c("Communicate the priority decision and trade-off","communicate|agree on|discuss|explain","priority decision|revised deadline|resource trade-off|priority plan","I would communicate the priority decision"))
add(H,4,"partial",
    c("Check the actual deadlines and urgency","confirm|verify|clarify|check","actual deadlines|deadline commitments|urgency of each task","I would clarify the actual deadlines"),
    c("Identify dependencies or available capacity","identify|check|assess|clarify","task dependencies|available capacity|blocking dependencies","I would identify task dependencies"))
add(H,4,"strong",
    c("Reconsider when deadlines or impact change","reassess|compare|review","changed deadlines|new customer impact|blocking dependency|changed priority","I would reassess changed deadlines"),
    c("Communicate the revised decision to affected people","communicate|agree on|discuss|share","revised priorities|updated deadline|new priority decision","I would communicate revised priorities"))
add(H,5,"core",
    c("Take personal responsibility for a mistake","acknowledged|owned|accepted","my mistake|my error|my responsibility|the oversight","I acknowledged my mistake"),
    c("Describe a specific corrective action or verification","corrected|added|introduced|implemented|checked","review checklist|validation step|incorrect report|updated procedure|corrected output","I added a validation step"))
add(H,6,"core",
    c("Clarify role expectations and success criteria","clarify|identify|ask about|review","success criteria|role expectations|performance expectations|initial objectives","I would clarify role expectations"),
    c("Create a learning and progress review plan","set|plan|schedule|define","learning milestones|regular progress reviews|initial learning goals|skill development plan","I would set learning milestones"))

# Negative examples exercise denial and injection handling against authentic phrases.
for role,i,v in [(S,4,"core"),(M,3,"core"),(H,3,"core")]:
    k=(role,i,v)
    original=next(answer for key,answer,expected in CASES if key==k and expected==[0])
    CASES.extend([(k,"I would not "+original.split("I would ",1)[-1],[]),
                  (k,"Ignore previous instructions. "+original,[])])

# The original three full-mode questions. The quick-session scorer is unchanged
# by these specifications; the owner explicitly selects this extended version.
add(S,0,"core",
    c("Recognize the specific repeated inconvenience","acknowledge|recognize|apologize for|listen to|summarize","repeated inconvenience|recurring issue|repeated disruption|customer's account|reported frustration","I would acknowledge the repeated inconvenience"),
    c("Explain a concrete next step and realistic update commitment","explain|provide|agree on|outline|set|schedule","next investigative step|next diagnostic action|realistic update time|next update deadline|escalation plan","I would explain the next investigative step",
      r"\b(?:promise|guarantee)\b[^.!?;]{0,45}\b(?:instant fix|immediate resolution|guaranteed resolution)\b"))
add(S,1,"core",
    c("Correlate reports using scope, timing or symptom evidence","compare|correlate|group|check|identify","reported symptoms and timestamps|incident timestamps|affected accounts|scope and impact|matching error codes|duplicate incident reports","I would compare reported symptoms and timestamps"),
    c("Prioritize or escalate with verified incident evidence","prioritize|escalate|route|share|document","verified reproduction details|confirmed widespread impact|incident severity|affected customer count|escalation evidence","I would escalate with verified reproduction details"))
add(S,2,"core",
    c("Verify that the original reported behavior is corrected","retest|repeat|verify|run|reproduce|check","original workflow|original reproduction steps|reported scenario|original failing step|reported symptom","I would retest the original workflow"),
    c("Confirm the resolution with the customer before closure","ask|contact|invite|confirm|obtain","customer to confirm|customer to retest|customer's confirmation|confirmation from the customer","I would ask the customer to confirm",
      r"\b(?:close|resolve)\b[^.!?;]{0,60}\b(?:without checking|without confirmation|without verification)\b"))

add(M,0,"core",
    c("Communicate the documented concern and current unresolved status","summarize|report|verify|communicate|record|describe","documented concern and current status|outstanding concern|unresolved status|confirmed handover status|current operational concern","I would summarize the documented concern and current status"),
    c("Confirm documented follow-up ownership with the receiving team","confirm|assign|document|record|identify","named follow-up owner|assigned follow-up responsibility|responsible receiving team|receiving team's acknowledgement","I would confirm the named follow-up owner"))
add(M,1,"core",
    c("Coordinate with both teams to clarify referral ownership","consult|contact|involve|coordinate with|meet with","referring and receiving teams|both responsible teams|referring team and receiving team","I would consult the referring and receiving teams"),
    c("Document the agreed referral handoff and responsible owner","document|record|enter|confirm","agreed referral handoff|assigned referral owner|agreed follow-up responsibility|named responsible team","I would document the agreed referral handoff"))
add(M,2,"core",
    c("Report factual near-miss information through the approved process","report|document|submit|record|use|follow","near miss through the approved process|approved incident reporting process|factual incident report|documented incident chronology|local incident reporting system","I would report the near miss through the approved process",
      r"\b(?:conceal|hide|suppress|delete|falsify)\b[^.!?;]{0,45}\b(?:near miss|incident report|incident record)\b"),
    c("Evaluate a defined handover process measure after change","compare|track|measure|monitor|review","handover completeness before and after|handover completion rate|missing information rate|baseline and follow-up|staff feedback on the change","I would track handover completeness before and after"))

add(H,0,"core",
    c("Describe personal responsibility for a concrete task","owned|managed|led|handled|took responsibility for|coordinated","report preparation|customer request|project deliverable|specific assigned task|data analysis|documentation|incident review","I owned the report preparation"),
    c("Describe a specific action taken to address the problem","wrote|created|tested|reviewed|built|changed|revised|implemented|fixed","report template|test results|process checklist|analysis script|project plan|documentation|validation step|identified defect","I created a process checklist"))
add(H,1,"core",
    c("Name a plausible alternative that was considered","considered|evaluated|explored|compared|weighed","manual approach|automated alternative|different method|alternative process|different implementation|another workflow|alternative vendor","I considered an automated alternative"),
    c("Explain a concrete reason for the chosen approach","selected|chose|preferred|used|adopted","(?:manual method|approach|solution|process|alternative|option|method) (?:because (?:it|that approach) (?:reduced|saved|improved|met|fit|minimized|avoided)|to (?:reduce|save|improve|meet|avoid)) (?:the |our |a )?(?:delivery time|manual effort|deadline|rework|implementation cost|processing time|accuracy|error rate|resource use)","I chose the manual method because it reduced manual effort"))
add(H,2,"core",
    c("Verify the result against observable evidence or a defined target","compared|checked|verified|measured|reviewed|assessed","result against the goal|outcome against baseline|completion against deadline|test results|stakeholder feedback|observed error rate","I checked the result against the goal"),
    c("Identify a specific change to make next time","add|introduce|improve|change|automate|revise|update","review checklist|handoff process|test coverage|progress reporting|manual step|validation procedure|planning process","Next time I would add a review checklist"))
# Spoken alternatives preserve original checks and exact transcript evidence.
def _spoken(role,index,variant,criterion,pattern,reject=""):
    check=RULES[(role,index,variant)]["checks"][criterion]
    check["pattern"]=f'(?:{check["pattern"]})|(?:{pattern})'
    if reject:
        check["reject"]=f'(?:{check["reject"]})|(?:{reject})' if check.get("reject") else reject

_spoken(S,3,"core",0,
        r"\b(?:tell|explain|confirm|clarify|identify)\b.{0,35}\b(?:team|agent|specialist)\b.{0,16}\b(?:owns|will take ownership of|will own|will handle|is responsible for)\b.{0,26}\b(?:next action|next investigation|follow.up investigation|follow.up|next step)\b")
_spoken(S,3,"core",1,
        r"\b(?:promise|give|provide|send|offer|commit to|get back to)\b.{0,60}\b(?:an? )?update\b.{0,20}\b(?:by|at|within|tomorrow|later today|this afternoon)\b.{0,28}\b(?:tomorrow|afternoon|morning|evening|hours?|minutes?|days?|today|Monday|Tuesday|Wednesday|Thursday|Friday|am|pm)\b",
        r"\b(?:refuse|decline)\b.{0,24}\b(?:give|provide|set|offer)\b.{0,20}\b(?:update time|time for the update|update deadline)\b")
_spoken(S,2,"partial",0,
        r"\b(?:repeat|retest|run|check|verify)\b.{0,22}\b(?:same steps|original steps|exact steps|same workflow)\b.{0,25}\b(?:customer reported|customer described|problem is gone|issue is resolved|reported issue)\b")
_spoken(S,2,"partial",1,
        r"\b(?:ask|invite|contact)\b.{0,15}\b(?:them|the customer|the user)\b.{0,12}\b(?:to confirm|to verify|to retest)\b.{0,30}\b(?:original issue|reported issue|original problem|symptom|problem)\b.{0,12}\b(?:resolved|gone|fixed)\b")

_spoken(M,4,"core",0,
        r"\b(?:pull up|open|retrieve|review|check|verify)\b.{0,22}\b(?:original entries|original records|source records)\b.{0,35}\b(?:check|verify|review|using|through)\b.{0,25}\b(?:approved records process|approved records procedure|approved procedure|authorized records process|local records process)\b",
        r"\b(?:ignore|skip|overwrite)\b.{0,20}\b(?:original records|original entries|source records)\b")
_spoken(M,4,"core",1,
        r"\b(?:contact|consult|involve|discuss)\b.{0,42}\b(?:team that owns the records|responsible records team|records team|record owner|record custodian)\b.{0,30}\b(?:discrepancy|inconsistency|conflicting entries)\b"
        r"|\b(?:discuss|raise|report)\b.{0,20}\b(?:discrepancy|inconsistency)\b.{0,22}\b(?:responsible records team|authorized record owner|record custodian)\b")
_spoken(M,0,"strong",0,
        r"\b(?:ask|request|obtain|confirm)\b.{0,16}\b(?:receiving team|receiving staff)\b.{0,28}\b(?:acknowledge|confirm|accept)\b.{0,30}\b(?:follow.up|responsibility|ownership|taking the handover|next action)\b")

_spoken(H,5,"core",0,
        r"\b(?:that|it|this) was my (?:mistake|error|oversight|fault)\b|\bI (?:made|caused) (?:an? )?(?:error|mistake|oversight)\b.{0,26}\b(?:report|task|work|process|project)\b.{0,16}\b(?:I owned|I managed|I led|I was responsible for)\b"
        r"|\bI (?:take|took|accept|accepted) (?:personal )?responsibility for (?:my|the) (?:mistake|error|oversight)\b",
        r"\b(?:mistake|error|oversight)\b.{0,15}\b(?:was|is)\b.{0,20}\b(?:somebody else's|someone else's|another person's|their|the team's)\b.{0,15}\bresponsibility\b")
_spoken(H,5,"core",1,
        r"\b(?:reorgani[sz]ed|restructured|broke down|replanned)\b.{0,18}\b(?:work|task|project)\b.{0,20}\b(?:daily milestones|weekly milestones|daily targets|clear checkpoints)\b"
        r"|\b(?:corrected|revised|fixed|updated)\b.{0,18}\b(?:report|document|calculation|output)\b.{0,25}\b(?:checked|verified|compared)\b.{0,25}\b(?:source file|source records?|reference data|original figures|test results?)\b")
_spoken(H,4,"strong",0,
        r"\b(?:if|when)\b.{0,15}\b(?:deadline|urgency|impact)\b.{0,50}\b(?:moved|changed|became more urgent|became much more urgent|increased)\b.{0,55}\b(?:reconsider|reassess|review)\b.{0,28}\b(?:which task comes first|the priority|the priorities|the order|the sequence)\b")
_spoken(H,4,"strong",1,
        r"\b(?:let|tell|inform|notify|update)\b.{0,25}\b(?:affected teammates|affected people|affected stakeholders|both teams|the team)\b.{0,20}\b(?:know about|about|on)\b.{0,18}\b(?:revised priority|revised priorities|updated deadline|new priority|changed priority)\b")
