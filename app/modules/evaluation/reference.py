"""Deterministic, question-specific server reference coverage; not semantic AI grading."""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from app.db.models import Evaluation, InterviewTurn

VERSION = 2
RUBRIC = "reference-coverage-v2"
WORDS = re.compile(r"[a-z0-9]+")
NO_ANSWER = re.compile(r"^(?:i\s+(?:do not|don't|dont)\s+know|i have no idea|no idea|not sure|sorry,? i (?:do not|don't) know|pass|skip|idk)(?:[.!?,\s]|$)")

def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).lower().replace("’", "'").replace("‘", "'").split())

@lru_cache(maxsize=1)
def rubrics():
    return json.loads(Path(__file__).with_name("reference_rubrics.json").read_text(encoding="utf-8"))

def detect(answer, question, rule):
    clean, expected = normalize(answer), normalize(question)
    words = WORDS.findall(clean)
    question_words = set(WORDS.findall(expected))
    no_evidence = (len(words)<2 or clean==expected or
                   (len(words)>2 and all(w in question_words for w in words)) or
                   (NO_ANSWER.match(clean) and len(words)<=9))
    checks = []
    for check in rule["checks"]:
        evidence = ""
        if not no_evidence:
            for term in check["terms"]:
                pattern = r"(?<![a-z0-9])" + ".*?".join(re.escape(x) for x in normalize(term).split(".*")) + r"[a-z]*(?![a-z0-9])"
                match = re.search(pattern, clean)
                if match:
                    evidence = match.group(0)
                    break
        checks.append({"label":check["label"],"detected":bool(evidence),"evidence":evidence})
    matched = sum(c["detected"] for c in checks)
    return {"matched":matched,"total":len(checks),"score":int(matched*100/len(checks)+0.5),
            "checks":checks,"noEvidence":bool(no_evidence)}

def build_report(session, turns):
    saved = json.loads(session.practice_plan or "{}")
    topic = saved.get("topic")
    role = saved.get("practice")=="role"
    if not topic and not role:
        return None
    if [(t.sequence,t.speaker) for t in turns] != [(i,"ai" if i%2==0 else "candidate") for i in range(6)]:
        return None
    items = []
    for i in range(3):
        question, answer = turns[i*2].content, turns[i*2+1].content
        key = topic or saved["sources"][i]
        spec = rubrics().get(key)
        if not spec:
            return None
        rule = spec["role"] if role else spec["topic"][i]
        actual, expected = normalize(question), normalize(rule["question"])
        if actual != expected and not (role and actual.endswith(expected)):
            return None
        coverage = detect(answer,question,rule)
        missed = [c["label"] for c in coverage["checks"] if not c["detected"]]
        if coverage["noEvidence"]:
            feedback = "No substantive answer was detected. Review the outline and explain it in your own words."
        elif missed:
            feedback = "Your answer did not demonstrate these reference points: " + "; ".join(missed) + ". Review the outline, then give a concrete explanation."
        else:
            feedback = "All reference points were detected. Compare your reasoning with the outline; matching phrases does not prove correctness."
        items.append({"i":i,"question":question,"coverage":coverage,"feedback":feedback,
                      "guide":f"/v2-static/public-guides/{key}.html"})
    matched = sum(x["coverage"]["matched"] for x in items)
    total = sum(x["coverage"]["total"] for x in items)
    return {"rubric":RUBRIC,"items":items,"matched":matched,"total":total,"complete":True,
            "score":int(matched*100/total+0.5),
            "transcript_words":sum(len(WORDS.findall(normalize(t.content))) for t in turns if t.speaker=="candidate"),
            "speaking_pace":None}

def load_report(db, session):
    stored = db.scalar(select(Evaluation).where(Evaluation.session_id==session.id,Evaluation.version==VERSION))
    if stored is not None:
        report = json.loads(stored.feedback)
        if report.get("rubric")==RUBRIC and report.get("score")==stored.score:
            return report
        return None
    # Existing completed transcripts remain reviewable without changing historical records.
    turns = list(db.scalars(select(InterviewTurn).where(InterviewTurn.session_id==session.id).order_by(InterviewTurn.sequence).limit(7)))
    return build_report(session,turns)

def persist_report(db, session):
    if not session.practice_plan:
        return
    db.flush()
    report = load_report(db,session)
    if report is not None:
        db.add(Evaluation(session_id=session.id,version=VERSION,score=report["score"],
                          feedback=json.dumps(report,ensure_ascii=False)))
