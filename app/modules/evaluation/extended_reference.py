"""Conservative extended role reference coverage, not semantic AI grading.

A criterion requires an exact affirmative excerpt. Curated regex checks may
miss correct paraphrases; independent human calibration is still required.
Rule data is frozen in the server-owned interview plan.
"""
import copy
from functools import lru_cache
import importlib
import re
from app.modules.evaluation.reference import NO_ANSWER, normalize
from app.modules.evaluation.claim_evidence import INJECTION

LEGACY_VERSION="extended-reference-v1"
VERSION="extended-reference-v2"
from app.modules.evaluation.frontend_spoken_reference import VERSION as FRONTEND_VERSION, revised
CURRENT_VERSIONS={VERSION,FRONTEND_VERSION}
MODULES=("extended_data_analyst_rules","extended_software_rules","extended_web_rules",
         "extended_analytical_rules","extended_business_rules","extended_people_rules","extended_behavioral_rules")
NEGATION=re.compile(r"\b(?:did not|didn't|do not|don't|does not|doesn't|would not|wouldn't|should not|shouldn't|cannot|can't|never|no need|not necessary|not)\b",re.I)
WORD=re.compile(r"[\w'-]+",re.U)

def registry():
    result={}
    for module in MODULES:
        name="app.modules.evaluation."+module
        try:
            source=importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name==name:continue
            raise
        for key,spec in source.RULES.items():
            if key in result:raise ValueError("Duplicate extended reference key")
            result[key]=revised(key,spec)
    return result

@lru_cache(maxsize=4096)
def _compiled(pattern):
    # Version-frozen rule strings are reused across plans and answers. A
    # bounded cache avoids Python's smaller global regex-cache churn.
    return re.compile(pattern,re.I)


def valid_spec(spec):
    checks=spec.get("checks",[])
    if not 2<=len(checks)<=3 or not spec.get("outline"):return False
    try:
        if len({c["label"] for c in checks})!=len(checks):return False
        for c in checks:
            if not c["label"] or not c["pattern"]:return False
            _compiled(c["pattern"])
            if c.get("reject"):_compiled(c["reject"])
            if c.get("allow_negation"):_compiled(c["allow_negation"])
    except (KeyError,TypeError,re.error):return False
    return True

def full_role_specs(slug,focus,article):
    # Article-based full practice uses different topic prompts. Do not apply
    # unrelated role criteria. Behavioral questions have their own rubric.
    if article:return {}
    rubric_slug="behavioral" if focus=="behavioral" else slug
    rules=registry()
    keys=[(rubric_slug,i,"core") for i in range(3,7)]+[(rubric_slug,i,v) for i in range(5) for v in ("partial","strong")]
    if not all(key in rules and valid_spec(rules[key]) for key in keys):return {}
    core_keys=[(rubric_slug,i,"core") for i in range(3)]
    if all(key in rules and valid_spec(rules[key]) for key in core_keys):keys.extend(core_keys)
    return {key:copy.deepcopy(rules[key]) for key in keys}

def attach(question,key,spec,version=None):
    version=version or (FRONTEND_VERSION if key[0]=="frontend" else VERSION)
    question.update(extended_rule=":".join(map(str,key)),extended_rubric_version=version,
                    checks=copy.deepcopy(spec["checks"]),guidance=spec["outline"])

def bounded_parts(part):
    # Voice recognition may omit punctuation for an entire turn. Keep exact
    # word-boundary windows with a small overlap; no generated or normalized quotes.
    if len(part)<=400:
        yield part
        return
    tokens=list(re.finditer(r"\S+",part))
    i=0
    while i<len(tokens):
        start=tokens[i].start();j=i
        while j<len(tokens) and tokens[j].end()-start<=360:j+=1
        if j==i:
            i+=1;continue
        end=tokens[j-1].end();yield part[start:end]
        if j==len(tokens):break
        i=max(i+1,j-10)


def acceptable_part(part,rule,version):
    check=part
    if version in CURRENT_VERSIONS and rule.get("allow_negation"):
        # Only the precise, authored invariant phrase is exempt. Other denial
        # and the rule's whole-answer contradiction veto remain active.
        check=_compiled(rule["allow_negation"]).sub(" ",check)
    return not NEGATION.search(check)


def evaluate(text,question,spec=None,version=None):
    if isinstance(question,str):question={"text":question}
    version=version or question.get("extended_rubric_version") or VERSION
    if version not in {*CURRENT_VERSIONS,LEGACY_VERSION}:return None
    spec=spec if spec is not None else {"checks":question.get("checks",[]),"outline":question.get("guidance","")}
    if not valid_spec(spec):return None
    clean=normalize(text)
    words=WORD.findall(clean)
    denied=(len(words)<3 or len(set(words))<3 or clean==normalize(question["text"])
            or bool(NO_ANSWER.match(clean)) or bool(re.search(INJECTION,text,re.I)))
    parts=[part.strip() for part in re.split(r"(?<=[.!?])\s+|[;!?]+\s*",text) if part.strip()]
    checks=[]
    for rule in spec["checks"]:
        evidence=""
        if not denied and not (rule.get("reject") and _compiled(rule["reject"]).search(text)):
            for part in parts:
                if not acceptable_part(part,rule,version):continue
                windows=bounded_parts(part) if version in CURRENT_VERSIONS else ([part] if len(part)<=400 else [])
                for window in windows:
                    for match in _compiled(rule["pattern"]).finditer(window):
                        excerpt=match.group(0).strip()
                        if 12<=len(excerpt)<=400 and len(set(w.lower() for w in WORD.findall(excerpt)))>=3:
                            evidence=excerpt;break
                    if evidence:break
                if evidence:break
        checks.append({"label":rule["label"],"detected":bool(evidence),"evidence":evidence})
    matched=sum(c["detected"] for c in checks);total=len(checks)
    return {"matched":matched,"total":total,"score":round(100*matched/total),"checks":checks,
            "noEvidence":not matched,"rubric_version":version}

def evaluate_question(question,text):
    if question.get("extended_rubric_version") not in {*CURRENT_VERSIONS,LEGACY_VERSION} or question.get("kind") not in ("core","follow-up") or question.get("source") not in ("reference","practice","follow-up"):
        return None
    return evaluate(text,question)

def reference_tip(question,coverage):
    missing=[c["label"] for c in coverage["checks"] if not c["detected"]]
    start=("Reference points not demonstrated: "+"; ".join(missing)+". " if missing
           else "All available reference points detected. ")
    return start+"Practice outline: "+question["guidance"]
