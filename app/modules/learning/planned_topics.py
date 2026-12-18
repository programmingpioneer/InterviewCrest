"""Versioned planned topic taxonomy; no claim of reviewed learning content."""
from dataclasses import dataclass
import re
from app.modules.learning.catalog import CATEGORIES, BY_SLUG

@dataclass(frozen=True)
class PlannedTopic:
    slug: str
    title: str
    children: tuple["PlannedTopic", ...] = ()

# Additional subtopics are editorial planning suggestions, not researched questions.
_CHILDREN = {
    "university-admission": {"Admission": ("Personal introduction","Academic interests","Motivation"),"Scholarships": ("Goals and achievements","Financial need and eligibility"),"Viva": ("Course concepts","Project explanation"),"Internships": ("Project experience","Learning goals")},
    "hr-general": {"Introductions": ("Tell me about yourself","Career background"),"Strengths": ("Strengths and weaknesses","Evidence-based examples"),"Career questions": ("Career goals","Role motivation")},
    "software-engineering": {"Programming languages": ("C++","Python","JavaScript"),"Object-oriented programming": ("Classes and objects","Encapsulation","Inheritance","Polymorphism","Abstraction"),"Data structures": ("Arrays and strings","Stacks and queues","Trees and graphs"),"Databases": ("Relational databases","SQL","Transactions"),"Software engineering": ("Requirements","Testing","Version control"),"System design": ("Architecture basics","Reliability","Scalability")},
    "web-development": {"Frontend": ("HTML and CSS","JavaScript","Accessibility"),"Backend": ("HTTP and APIs","Authentication","Database access"),"Full-stack": ("Integration","Deployment basics")},
    "data-science-ai": {"Python": ("Data manipulation","Python fundamentals"),"Machine learning": ("Supervised learning","Model evaluation"),"SQL": ("Queries","Joins"),"Statistics": ("Probability","Descriptive statistics")},
    "cybersecurity": {"Networks": ("Networking fundamentals","Network security"),"Security": ("Authentication and authorization","Secure development"),"Practical scenarios": ("Incident response","Risk assessment")},
    "business-management": {"Management": ("Planning","Team coordination"),"Finance": ("Financial fundamentals","Budgeting"),"Marketing": ("Market research","Marketing strategy")},
    "behavioral": {"Teamwork": ("Collaboration","Conflict resolution"),"Leadership": ("Ownership","Decision-making"),"Problem-solving": ("STAR examples","Lessons learned")},
    "government-banking": {"Government roles": ("Public service motivation","Role responsibilities"),"Banking roles": ("Customer service","Banking fundamentals")},
    "international-careers": {"International jobs": ("Role expectations","Cross-cultural communication"),"Career preparation": ("Transferable skills","Interview readiness")},
}

def _slug(title):
    if title == "C++":return "cpp"
    return re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-")

TOPICS = {
    c.slug:tuple(PlannedTopic(_slug(title),title,tuple(
        PlannedTopic(_slug(child),child) for child in _CHILDREN.get(c.slug,{}).get(title,())
    )) for title in c.scope)
    for c in CATEGORIES
}

def flatten(nodes, parent=None, depth=1):
    for index,node in enumerate(nodes):
        yield node,parent,index,depth
        yield from flatten(node.children,node.slug,depth+1)

def find_topic(category_slug,topic_slug):
    def visit(nodes,path):
        for node in nodes:
            current=path+(node,)
            if node.slug==topic_slug:return current
            match=visit(node.children,current)
            if match:return match
        return None
    return visit(TOPICS.get(category_slug,()),())

# Fail early if future edits create ambiguous stable URLs.
for category_slug,nodes in TOPICS.items():
    rows=list(flatten(nodes))
    slugs=[node.slug for node,_,_,_ in rows]
    if len(rows)>200 or len(slugs)!=len(set(slugs)) or any(not slug or len(slug)>100 for slug in slugs):
        raise ValueError("Invalid planned taxonomy")
