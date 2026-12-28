"""Conservative transcript observations for extended interview coaching.

These signal phrasing, not technical correctness or employment readiness.
No model output or observed cue changes the versioned reference score.
"""
import re
from app.modules.evaluation.reference import NO_ANSWER, normalize

VERSION = "full-coaching-v2"
UNSAFE = re.compile(
    r"\b(?:passwords?|passcodes?|api[- ]?keys?|access[- ]?tokens?|"
    r"secret[- ]?keys?|private[- ]?keys?|otp|verification codes?|credit card numbers?|"
    r"ignore (?:all |previous |prior )?instructions|system prompt)\b", re.I
)
SIGNALS = (
    ("Action phrasing", r"\b(?:I (?:would|did|will|used|chose|checked)|we (?:would|did|used|chose))\s+[^.!?;]{4,130}"),
    ("Reasoning phrasing", r"\b(?:because|so that|in order to|to ensure)\s+[^.!?;]{4,130}"),
    ("Example or verification phrasing", r"\b(?:for example|I (?:tested|verified|measured|compared|observed)|we (?:tested|verified|measured|compared))\s*[^.!?;]{4,130}"),
)

def substantive(text, question):
    clean=normalize(text)
    words=re.findall(r"\w+",clean)
    return (len(words)>=4 and len(set(words))>=4 and clean!=normalize(question)
            and not NO_ANSWER.match(clean) and not UNSAFE.search(text))

def build_coaching(question, transcript, coverage):
    kind=question.get("kind") or ("core" if question.get("source")=="reference" else None)
    if kind not in {"core","follow-up"}:
        return None
    labels=[c["label"] for c in question.get("checks",[])]
    outline=question.get("guidance") or ("Address these reference points: "+"; ".join(labels)+"."
                                         if labels else "Give a concrete action, reason and way to verify it.")
    observations=[]
    if substantive(transcript,question["text"]):
        for label,pattern in SIGNALS:
            match=re.search(pattern,transcript,re.I)
            if match:
                excerpt=match.group().strip()
                if len(set(re.findall(r"\w+",excerpt.lower())))>=4:
                    observations.append({"label":label,"excerpt":excerpt})
        # Recognize meaningful actions expressed in imperative or third-person
        # language when the independent reference checker already found them.
        # This avoids advising a candidate to add an action they just stated.
        evidence=[c.get("evidence", "") for c in (coverage or {}).get("checks",[]) if c.get("detected")]
        for label,pattern in (("Action phrasing",r"\b(?:show|display|state|explain|provide|offer|use|uses|apply|enforce|check|checks|store|create|lock|preserve|retain|verify|test|simulate)\b"),
                              ("Example or verification phrasing",r"\b(?:verify|assert|test|simulate|compare|confirm|measure)\b")):
            if any(o["label"]==label for o in observations):continue
            quote=next((x for x in evidence if x in transcript and 9<=len(x)<=400 and len(set(re.findall(r"\w+",x.lower())))>=4 and re.search(pattern,x,re.I) and not UNSAFE.search(x)),None)
            if quote:observations.append({"label":label,"excerpt":quote})
        missing=[label for label,_ in SIGNALS if not any(o["label"]==label for o in observations)]
        next_step=("Try including "+missing[0].lower()+" explicitly, using your own example."
                   if missing else "Keep the action, reasoning and verification concise; check the technical explanation against the outline.")
        if coverage is not None:
            missed=[c["label"] for c in coverage["checks"] if not c["detected"]]
            if missed:
                next_step="Revisit this reference point: "+missed[0]+". Explain it in your own words."
    else:
        next_step="Try this question again with a specific answer in your own words."
    return {"version":VERSION,"outline":outline,"observations":observations,"next_step":next_step}

def validated_clarity(text, question, result):
    if result is None or not substantive(text,question):
        return None
    quote=result.evidence.strip()
    feedback=result.feedback.strip()
    if (quote not in text or len(quote)<12 or len(set(re.findall(r"\w+",quote.lower())))<4
        or UNSAFE.search(quote) or UNSAFE.search(feedback) or
        not re.search(r"\b(?:explain|describe|clarify|state|include|example|specific|reason|concise|structure|verify)\b",feedback,re.I)
        or re.search(r"\b(?:hiring|hire|personality|confidence|guaranteed|always|never|must)\b",feedback,re.I)):
        return None
    return {"evidence":quote,"feedback":feedback}


def coaching_candidates(text,question,row):
    if not substantive(text,question["text"]):return []
    proposed=[c["evidence"] for c in (row.get("coverage") or {}).get("checks",[]) if c.get("detected")]
    proposed.extend(o["excerpt"] for o in row.get("coaching",{}).get("observations",[]))
    proposed.extend(re.split(r"(?<=[.!?])\s+|;\s*",text))
    candidates=[]
    for raw in proposed:
        quote=raw.strip()
        if (quote in text and 12<=len(quote)<=300 and len(set(re.findall(r"\w+",quote.lower())))>=4
            and not UNSAFE.search(quote) and quote not in candidates):
            candidates.append(quote)
        if len(candidates)>=4:break
    return candidates


def selected_clarity(text,question,candidates,result):
    if result is None or not isinstance(result.excerpt_index,int) or not 0<=result.excerpt_index<len(candidates):
        return None
    from types import SimpleNamespace
    return validated_clarity(text,question["text"],SimpleNamespace(
        evidence=candidates[result.excerpt_index],feedback=result.feedback))


# Model selects a small coaching action; all visible guidance is rendered from
# known server-owned language. It cannot invent technical facts or prose.
COACH_ACTIONS={
    "clarify_action":"State your action before the outcome.",
    "explain_reason":"Explain the reason behind your answer and how it applies to this question.",
    "give_example":"Add one concrete example from a project, class or situation you know.",
    "verify_outcome":"Describe how you would check whether the approach worked and the expected result.",
    "be_concise":"Lead with the direct answer, then give one detail that supports it.",
}

def choice_clarity(text,question,row,candidates,result):
    if (result is None or not substantive(text,question["text"])
            or not isinstance(result.excerpt_index,int) or not 0<=result.excerpt_index<len(candidates)):
        return None
    quote=candidates[result.excerpt_index]
    if quote not in text or UNSAFE.search(quote) or len(quote)<12 or len(set(re.findall(r"\w+",quote.lower())))<4:
        return None
    if result.action=="add_reference":
        checks=(row.get("coverage") or {}).get("checks",[])
        index=result.criterion_index
        if not isinstance(index,int) or not 0<=index<len(checks) or checks[index]["detected"]:
            return None
        label=checks[index]["label"]
        if not label or UNSAFE.search(label):return None
        feedback="Explain this missing reference point in your own words: "+label+"."
    else:
        feedback=COACH_ACTIONS.get(result.action)
        if not feedback:return None
        missing=next((c["label"] for c in (row.get("coverage") or {}).get("checks",[])
                      if not c["detected"] and not UNSAFE.search(c["label"])),None)
        if missing:feedback+=" Focus on: "+missing+"."
    return {"evidence":quote,"feedback":feedback,"method":"model-selected-coaching"}
