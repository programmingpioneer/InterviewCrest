"""Deterministic guide suggestions from validated coaching feedback.

Only a fixed catalogue of public guide identifiers is returned. No transcript,
private feedback or user identifiers appear in URLs. This is topic matching,
not a new assessment or another model call.
"""
import re
from app.modules.evaluation.service import EvaluationReport

GUIDES = {
    "star-method": ("Answer with the STAR method", "Practice structuring a concrete example.", "all"),
    "problem-solving": ("Explain your problem-solving process", "Practice explaining requirements, reasoning and tests.", "all"),
    "first-interview": ("Prepare for your first interview", "Prepare examples from coursework, projects or internships.", "student"),
    "architecture-tradeoffs": ("Discuss architecture and trade-offs", "Practice comparing design choices and constraints.", "experienced"),
    "leadership-ownership": ("Communicate leadership and ownership", "Practice describing decisions and personal contributions.", "experienced"),
    "interviewer-questions": ("Prepare questions for the interviewer", "Prepare role-relevant questions and clarify expectations.", "all"),
}
RULES = (
    ("star-method", r"\b(?:star|structure|structured|examples?|specific|detail|clarity|concise|results?|communication)\b"),
    ("problem-solving", r"\b(?:problem.solving|reasoning|debugging|edge cases?|testing|algorithms?|complexity)\b"),
    ("architecture-tradeoffs", r"\b(?:architecture|system design|trade.offs?|scalability|reliability)\b"),
    ("leadership-ownership", r"\b(?:leadership|ownership|collaboration|teamwork|delegation|decisions?)\b"),
    ("first-interview", r"\b(?:coursework|internships?|first interview|academic projects?)\b"),
    ("interviewer-questions", r"\b(?:ask questions|interviewer questions|company research|job description)\b"),
)

def suggest_guides(report: EvaluationReport, level: str):
    stage = "student" if level in ("student","entry") else "experienced" if level in ("mid","senior") else "all"
    feedback = " ".join([*report.improvements,*report.next_steps,*(a.feedback for a in report.answers)]).casefold()
    selected = []
    def add(key, basis):
        title, action, audience = GUIDES[key]
        if len(selected)<3 and audience in ("all",stage) and not any(item["id"]==key for item in selected):
            selected.append({"id":key,"title":title,"action":action,"basis":basis})
    for key, pattern in RULES:
        if re.search(pattern, feedback):
            add(key,"feedback_topic")
    if len(selected)<2:
        if stage=="student":add("first-interview","career_stage")
        elif stage=="experienced":add("leadership-ownership","career_stage")
    for key in ("star-method","interviewer-questions","problem-solving"):
        if len(selected)>=2:break
        add(key,"general_practice")
    return selected
