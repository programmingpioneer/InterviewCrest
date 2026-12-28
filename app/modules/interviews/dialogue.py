"""Server-owned dialogue variations, safe evidence anchors and repeat plans.

Never echo arbitrary candidate transcript text into a spoken interviewer prompt;
no network or model call is required on the answer-to-next-question path.
"""
import re
from app.modules.evaluation.reference import normalize, NO_ANSWER
from app.modules.evaluation.claim_evidence import INJECTION

VERSION = 'dialogue-v1'

# Equivalent scenarios retain the original numbers, task and reference criteria.
CORE_VARIANTS = {
 'form-zoom': ('A form on a small screen stops fitting at high browser zoom. How would you check that its layout and controls still work?', 'A production form is clipped on a narrow viewport at high zoom. How would you verify its layout and usability?'),
 'stale-response': ('A user chooses two roles quickly, starting overlapping requests. How would you reproduce an older response winning, and prevent it?', 'In a role picker, two network responses arrive out of order. How would you test that race and keep the latest selection visible?'),
 'mic-accessibility': ('Imagine a microphone button in your project. How would you make it work for someone using a screen reader and keyboard instead of a mouse?', 'A live call microphone toggle must be accessible. How would you make its name, state and operation work for a keyboard and screen-reader user?'),
 'empty-api-response': ('A search for roles returns no results on one attempt and a temporary server failure on another. What should the interface do in each case?', 'Your role search API can return an empty successful result or a temporary failure. How should the interface distinguish and handle these outcomes?'),
 'last-seat-race': ('Two people try to reserve the final seat at once. How would you stop double booking and test the result?', 'Two simultaneous reservation requests compete for one available seat. How would you enforce the invariant and verify the outcome?'),
 'repeat-enrollment-term': ('A student takes the same course in different terms. How would you store enrollments without allowing duplicates in a single term?', 'Design enrollment records that allow one student to take a course again in a different academic term but prevent duplicates inside the same term. How would you model this?'),
 'count-semantics': ('A table contains completed interviews, some without scores. How would you count all interviews and only scored interviews in SQL, and why might the totals differ?', 'You are reporting completed interview counts and scored interview counts from SQL. Which counts would you use, and why could the results differ?'),
 'candidate-left-join': ('You need a report with every candidate, even someone who has never had an interview. How would your SQL count interviews per candidate?', 'A candidate activity report must retain candidates with zero interviews. How would you calculate each count in SQL?'),
 'missing-scores': ('Three interview scores are 0, 80 and missing. How would you handle incomplete rows before calculating and reporting their mean?', 'A report contains scores of 0, 80 and missing. What would you do about incomplete records before reporting the mean?'),
 'seat-invariant': ('A seat reservation receives a request for negative two seats. What should happen, and what should remain true afterward?', 'A caller submits a negative two-seat reservation to a booking service. How must the service respond, and what state invariant must hold?'),
 'inclusive-boundary': ('A scholarship requires at least 80 points. Which boundary test exposes an accidental greater-than check, and what should it assert?', 'A scholarship eligibility rule accepts scores of at least 80. Which regression test catches an incorrect strict greater-than comparison, and what outcome would you assert?'),
 'git-regression': ('A test used to pass last week but fails now. How would you find the first Git commit that introduced the problem?', 'A previously passing test now fails. How would you isolate the first commit responsible for the regression?'),
}

OPENINGS = {
 'student': "Hi, I'm Alex, your AI practice interviewer. Class or personal project examples are welcome.",
 'entry': "Hi, I'm Alex, your AI practice interviewer. Let's start with a practical question.",
 'mid': "Hi, I'm Alex, your AI practice interviewer. Walk me through how you solve practical problems.",
 'senior': "Hi, I'm Alex, your AI practice interviewer. I'll explore your reasoning and decisions.",
 'lead': "Hi, I'm Alex, your AI practice interviewer. Let's discuss decisions and how you verify outcomes.",
}

# Recognizable concepts, not raw excerpts. The phrase must occur in a detected
# exact evidence excerpt from this answer; no free-text interpolation.
TOPIC_ANCHORS = {
 'form-zoom': ((r'\breflow\b|\bwrap(?:ping|s|ped)?\b', 'layout reflow'),(r'\bzoom\b','browser zoom'),(r'\b(?:keyboard|tab order)\b','keyboard navigation')),
 'stale-response': ((r'\babort\s*controller\b|\bcancel(?:ling|ling|led|s)?\b.{0,35}\brequest','request cancellation'),(r'\brequest sequenc(?:e|ing)\b|\bsequence numbers?\b|\brequest (?:id|identifier)s?\b','request sequencing'),(r'\b(?:stale|older) responses?\b','stale responses')),
 'mic-accessibility': ((r'\baria[- ]pressed\b','the pressed state'),(r'\b(?:screen reader|screenreader)\b','screen readers'),(r'\b(?:keyboard|tab key)\b','keyboard navigation')),
 'empty-api-response': ((r'\b(?:empty state|no results|empty result)\b','the empty state'),(r'\bretr(?:y|ies|ying)\b','retrying'),(r'\b(?:error message|server error)\b','error handling')),
 'last-seat-race': ((r'\b(?:transaction|transactions)\b','transactions'),(r'\b(?:lock|locking|row lock)\b','locking'),(r'\batomic\b','atomic updates')),
 'repeat-enrollment-term': ((r'\b(?:unique constraint|composite key|unique key)\b','unique constraints'),(r'\b(?:academic term|term id|semester)\b','the academic term')),
 'count-semantics': ((r'\bcount\s*(?:\(\s*\*\s*\)|star\b|asterisk\b)','counting all rows'),(r'\bcount\s*(?:\(\s*(?:score|column)\s*\)|score\b)','counting scored rows'),(r'\b(?:non[- ]?null|null values?)\b','missing scores')),
 'candidate-left-join': ((r'\bleft\s+(?:outer\s+)?join\b','a left join'),(r'\b(?:interview id|interview_id)\b','the interview identifier')),
 'missing-scores': ((r'\b(?:null|missing)\b','missing scores'),(r'\b(?:mean|average)\b','the mean')),
 'seat-invariant': ((r'\b(?:validation|validate|reject|refuse)\b','input validation'),(r'\b(?:inventory|available seats)\b','the seat inventory')),
 'inclusive-boundary': ((r'\b(?:boundary|edge case)\b','boundary testing'),(r'\b(?:at least|exactly)\s+80\b','the threshold of 80')),
 'git-regression': ((r'\bgit\s+bisect\b|\bbisect\b','Git bisect'),(r'\b(?:good|passing) commit\b','a known passing commit')),
}
COMMON_ANCHORS = ((r'\b(?:performance trace|network panel|request waterfall)\b','performance measurements'),(r'\b(?:keyboard focus|focus indicator|focus order)\b','keyboard focus'),(r'\b(?:test case|regression test|automated test)\b','testing'),(r'\b(?:trade[- ]offs?|alternatives)\b','trade-offs'),(r'\b(?:baseline|before and after)\b','comparison with a baseline'),(r'\b(?:shared goal|common goal)\b','a shared goal'),(r'\b(?:feedback|stakeholder feedback)\b','feedback'),(r'\b(?:reconcile|reconciliation)\b','reconciling records'),(r'\b(?:validation set|held[- ]out)\b','validation'),(r'\b(?:monitoring|monitor)\b','monitoring'))

# Each alternate asks for the same partial/strong criterion as the frozen probe.
PROBE_VARIANTS = {
 'form-zoom': ('At 200 percent zoom, how would you check that the form reflows and its controls remain reachable?', 'How would you verify both the keyboard order and layout reflow at high zoom?'),
 'stale-response': ('How would you reproduce the earlier network response arriving after the newer one?', 'How would you verify that a late response cannot change the currently selected role?'),
 'mic-accessibility': ('What would a screen-reader user hear to know that the microphone is muted?', 'How would you verify the microphone button works without a mouse?'),
 'count-semantics': ('Why could the count of scored records be smaller than the count of all interviews?', 'What small sample would you use to verify the two SQL totals?'),
 'candidate-left-join': ('What would the joined row contain for someone without any interviews?', 'How would you test the count using a candidate with no matching interviews?'),
 'missing-scores': ('What would you check before replacing an absent score?', 'How would you compare the result using different assumptions about missing data?'),
 'seat-invariant': ('What response should a caller receive for a rejected reservation?', 'How would you demonstrate that a rejected reservation leaves the available seats unchanged?'),
 'inclusive-boundary': ('Which exact input and expected result would belong in that boundary test?', 'How would you make the regression test fail before you apply the fix?'),
 'git-regression': ('How would you identify a known passing revision to start from?', 'How would you confirm that the commit you identified actually introduced the regression?'),
 'empty-api-response': ('What should the interface display for a successful but empty response?', 'What retry policy would protect the service when the failure is temporary?'),
 'last-seat-race': ('What stops both requests from booking that one final seat?', 'How would you test and verify that precisely one reservation succeeds?'),
 'repeat-enrollment-term': ('Which fields identify an enrollment within one academic term?', 'How would you test that a second enrollment in the same term is rejected?'),
}
KNOWN_CUES = frozenset('You mentioned '+label+'.' for patterns in [*TOPIC_ANCHORS.values(), COMMON_ANCHORS] for _,label in patterns)

def opening(level):
 return OPENINGS.get(level,OPENINGS['entry'])

def next_variant(previous_states,slug,level,focus,duration,article):
 """Previous states are newest first and already fenced to the same owner."""
 if article or duration not in (60,300,900):return 0
 for state in previous_states:
  if (state.get('role_slug'),state.get('level'),state.get('focus'),state.get('duration_seconds'),state.get('article',''))!=(slug,level,focus,duration,article):continue
  if not state.get('finished') or not any(a.get('text','').strip() and not a.get('skipped') for a in state.get('answers',[])):continue
  old=state.get('dialogue_variant',0)
  return ((old if type(old) is int and 0<=old<3 else 0)+1)%3
 return 0

def vary_questions(questions,level,variant,article,duration):
 """Change new plans only; move intact core/probe pairs with frozen rubrics."""
 if article:return questions
 variant=variant if type(variant) is int and 0<=variant<3 else 0
 for q in questions:
  pair=CORE_VARIANTS.get(q.get('reference_rule'))
  if pair and (level in {'student','senior','lead'} or variant):
   q['text']=pair[0 if level=='student' or (level in {'entry','mid'} and variant==1) else 1]
 if not variant or duration not in (300,900) or len(questions)!=14:return questions
 blocks=[questions[i:i+2] for i in range(0,10,2)]
 first=blocks[:3];blocks=first[variant:]+first[:variant]+blocks[3:]
 tail=questions[10:12]
 if variant==1:blocks[3],blocks[4]=blocks[4],blocks[3]
 elif variant==2:tail=list(reversed(tail))
 result=[]
 for core,probe in blocks:
  probe['parent_index']=len(result);result.extend((core,probe))
 return result+tail+questions[12:]

def safe_cue(parent,row):
 text=normalize(str(row.get('text','')));coverage=row.get('coverage') or {}
 if row.get('skipped') or not text or NO_ANSWER.match(text) or re.search(INJECTION,text,re.I) or text==normalize(parent.get('text','')) or coverage.get('noEvidence') or not coverage.get('matched'):return ''
 excerpts=[]
 for check in coverage.get('checks',[]):
  evidence=normalize(str(check.get('evidence','')))
  if check.get('detected') is True and evidence and evidence in text:excerpts.append(evidence)
 topic=parent.get('reference_rule');patterns=TOPIC_ANCHORS.get(topic,())+COMMON_ANCHORS
 for pattern,label in patterns:
  if any(re.search(pattern,excerpt,re.I) for excerpt in excerpts):return 'You mentioned '+label+'.'
 return ''

def adapt_probe(parent,row,slot,variant):
 """Use only a grounded, server-authored cue and an equivalent scored probe."""
 slot.pop('dialogue_cue',None)
 cue=safe_cue(parent,row)
 if not cue:return
 slot['dialogue_cue']=cue
 variants=PROBE_VARIANTS.get(parent.get('reference_rule'))
 if variants and slot.get('extended_rule') and variant in ('partial','strong'):
  slot['text']=variants[variant=='strong']
