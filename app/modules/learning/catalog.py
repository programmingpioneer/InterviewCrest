"""Owner-approved planning directory. Not a published question bank or database seed."""
from dataclasses import dataclass

@dataclass(frozen=True)
class PlannedCategory:
    slug: str
    name: str
    group: str
    description: str
    scope: tuple[str, ...]

CATEGORIES = (
    PlannedCategory("university-admission","University & Admission","education","Prepare for academic interviews and early opportunities.",("Admission","Scholarships","Viva","Internships")),
    PlannedCategory("hr-general","HR & General","career","Prepare for common career and general interview conversations.",("Introductions","Strengths","Career questions")),
    PlannedCategory("software-engineering","Software Engineering","technology","Explore programming, problem-solving and software design.",("Interview fundamentals","Programming languages","Object-oriented programming","Data structures","Databases","Software engineering","System design")),
    PlannedCategory("web-development","Web Development","technology","Prepare for frontend, backend and full-stack roles.",("Frontend","Backend","Full-stack")),
    PlannedCategory("data-science-ai","Data Science & AI","technology","Explore data, machine learning and analytical reasoning.",("Python","Machine learning","SQL","Statistics")),
    PlannedCategory("cybersecurity","Cybersecurity","technology","Prepare for security concepts and practical scenarios.",("Networks","Security","Practical scenarios")),
    PlannedCategory("business-management","Business & Management","business","Explore management, finance and marketing interviews.",("Management","Finance","Marketing")),
    PlannedCategory("behavioral","Behavioral Interviews","career","Practice communicating experiences and decisions.",("Teamwork","Leadership","Problem-solving")),
    PlannedCategory("government-banking","Government & Banking","career","Explore role-specific public-sector and banking preparation.",("Government roles","Banking roles")),
    PlannedCategory("international-careers","International Careers","career","Prepare for international career opportunities.",("International jobs","Career preparation")),
)
GROUPS={"education":"Education","career":"Career readiness","technology":"Technology","business":"Business"}
BY_SLUG={c.slug:c for c in CATEGORIES}
