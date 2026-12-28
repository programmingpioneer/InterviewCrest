"""Server-owned, role-aware focus catalogs; immutable historical labels remain readable."""
import re

FOCUS_TRACKS = {
    "role-core": ("Role Core & Problem Solving", "balanced"),
    "metrics-sql": ("Metrics & SQL Reasoning", "technical"),
    "behavioral-star": ("Behavioral & STAR Stories", "behavioral"),
    "system-tradeoffs": ("System & Trade-off Depth", "scenario"),
    "stakeholder": ("Stakeholder Communication", "behavioral"),
    "case-product": ("Case Study & Product Sense", "scenario"),
    "technical-code": ("Technical Architecture & Code", "technical"),
    "leadership": ("Leadership & Ownership", "behavioral"),
    "data-modeling": ("Data Modeling & Analytics", "technical"),
    "data-quality": ("Data Quality & Analysis", "scenario"),
    "statistics": ("Statistics & Model Evaluation", "technical"),
    "frontend-ui": ("UI & Accessibility", "technical"),
    "frontend-debug": ("Frontend Debugging", "scenario"),
    "backend-api": ("API & Database Reliability", "technical"),
    "software-testing": ("Code Quality & Testing", "technical"),
    "finance-analysis": ("Financial Analysis & Forecasting", "technical"),
    "finance-case": ("Financial Case Study", "scenario"),
    "civil-site": ("Site & Specification Review", "technical"),
    "civil-case": ("Site Coordination & Scenarios", "scenario"),
    "product-research": ("Product Research & Metrics", "technical"),
    "sales-pipeline": ("Sales Pipeline & Negotiation", "technical"),
    "sales-case": ("Customer Objection Scenarios", "scenario"),
    "support-resolution": ("Troubleshooting & Resolution", "technical"),
    "support-case": ("Customer Escalation Scenarios", "scenario"),
    "clinical-knowledge": ("Clinical Knowledge", "technical"),
    "patient-communication": ("Patient Communication", "behavioral"),
    "medical-ethics": ("Medical Ethics", "behavioral"),
    "clinical-case": ("Case Study", "scenario"),
    "teaching-methods": ("Teaching Methods", "technical"),
    "classroom-management": ("Classroom Management", "scenario"),
    "subject-knowledge": ("Subject Knowledge", "technical"),
    "learner-support": ("Learner Support & Communication", "behavioral"),
    "marketing-strategy": ("Marketing Strategy", "technical"),
    "campaign-case": ("Campaign Planning & Measurement", "scenario"),
    "creative-design": ("Design Process & Portfolio", "technical"),
    "design-case": ("Creative Problem Solving", "scenario"),
    "legal-reasoning": ("Legal Research & Reasoning", "technical"),
    "legal-ethics": ("Professional Ethics", "behavioral"),
    "legal-case": ("Case Analysis", "scenario"),
    "operations-planning": ("Operations & Planning", "technical"),
    "operations-case": ("Prioritization & Quality", "scenario"),
    "role-skill": ("Role-specific Knowledge", "technical"),
    "role-case": ("Practical Case Study", "scenario"),
}

COMMON = ("behavioral-star", "stakeholder", "leadership")
ROLE_OPTIONS = {
    "data-analyst": ("role-core","metrics-sql","data-quality","data-modeling",*COMMON),
    "data-scientist": ("role-core","statistics","data-modeling","data-quality",*COMMON),
    "software-engineering": ("role-core","technical-code","software-testing","system-tradeoffs",*COMMON),
    "frontend": ("role-core","frontend-ui","frontend-debug","technical-code",*COMMON),
    "backend": ("role-core","backend-api","system-tradeoffs","technical-code",*COMMON),
    "financial-analyst": ("role-core","finance-analysis","finance-case",*COMMON),
    "civil-engineer": ("role-core","civil-site","civil-case",*COMMON),
    "product-manager": ("role-core","product-research","case-product",*COMMON),
    "sales-executive": ("role-core","sales-pipeline","sales-case",*COMMON),
    "customer-support": ("role-core","support-resolution","support-case",*COMMON),
    "medical-officer": ("role-core","clinical-knowledge","patient-communication","medical-ethics","clinical-case",*COMMON),
    "general-hr": ("role-core","role-skill","role-case",*COMMON),
}

# Exact-word domain matching is deterministic and does not treat titles as instructions.
CUSTOM_DOMAINS = (
    (r"\b(?:doctor|physician|nurse|nursing|surgeon|medical|clinical|dentist|pharmacist|therapist|healthcare|paramedic|midwife)\b", "medical-officer"),
    (r"\b(?:teacher|educator|professor|lecturer|tutor|school principal|instructional|trainer)\b", "education"),
    (r"\b(?:software|programmer|developer|software engineer|web engineer|devops|site reliability)\b", "software-engineering"),
    (r"\b(?:data scientist|machine learning|ml engineer|statistician)\b", "data-scientist"),
    (r"\b(?:data analyst|analytics|business analyst|bi analyst)\b", "data-analyst"),
    (r"\b(?:accountant|finance|financial|auditor|bookkeeper|actuary)\b", "financial-analyst"),
    (r"\b(?:civil engineer|construction|site engineer|quantity surveyor)\b", "civil-engineer"),
    (r"\b(?:product manager|product owner)\b", "product-manager"),
    (r"\b(?:sales|account executive|business development)\b", "sales-executive"),
    (r"\b(?:customer support|customer service|help desk|technical support)\b", "customer-support"),
    (r"\b(?:marketing|advertising|social media|brand manager|seo|communications manager)\b", "marketing"),
    (r"\b(?:designer|graphic|illustrator|creative|ux|ui)\b", "design"),
    (r"\b(?:lawyer|attorney|paralegal|legal|solicitor)\b", "legal"),
    (r"\b(?:operations|logistics|supply chain|project manager|warehouse|procurement)\b", "operations"),
)
CUSTOM_OPTIONS = {
    "education": ("role-core","teaching-methods","classroom-management","subject-knowledge","learner-support",*COMMON),
    "marketing": ("role-core","marketing-strategy","campaign-case",*COMMON),
    "design": ("role-core","creative-design","design-case",*COMMON),
    "legal": ("role-core","legal-reasoning","legal-ethics","legal-case",*COMMON),
    "operations": ("role-core","operations-planning","operations-case",*COMMON),
}

ARTICLE_LABELS = {
    "star": ("STAR Structure & Evidence","Personal Actions & Outcomes","Trade-offs & Decisions"),
    "conflict": ("Conflict Resolution","Listening & Communication","Options & Shared Goals"),
    "caching": ("Caching & Cache Misses","System Reliability","Trade-offs & Verification"),
    "bottlenecks": ("Performance Diagnosis","Measurement & Evidence","Practical Bottleneck Scenarios"),
    "encapsulation": ("Encapsulation & Invariants","Access Control & Interfaces","Verification & Tests"),
    "common-mistakes": ("Answer Quality","Concrete Examples","Improvement Scenarios"),
    "clear-wording": ("Direct & Clear Wording","Personal Contribution","Observable Outcomes"),
    "improve-your-answer": ("Feedback & Revision","Practice & Evidence","Improvement Plan"),
    "tell-me-about-yourself": ("Relevant Introduction","Experience & Evidence","Role Fit"),
    "why-this-role": ("Motivation & Fit","Relevant Experience","Practical Career Goals"),
    "virtual-interview": ("Virtual Interview Preparation","Communication & Delivery","Practical Device Scenarios"),
    "questions-to-ask": ("Questions for Interviewers","Role & Team Understanding","Decision-making & Fit"),
}
ARTICLE_TRACKS={}
for slug,labels in ARTICLE_LABELS.items():
    ids=tuple(f"article-{slug}-{suffix}" for suffix in ("core","evidence","scenario"))
    ARTICLE_TRACKS[slug]=ids
    FOCUS_TRACKS.update({key:(label,family) for key,label,family in zip(ids,labels,("balanced","behavioral","scenario"))})


def custom_domain(title):
    lowered=title.casefold()
    if re.search(r"\b(?:frontend|front.end)\b",lowered):return "frontend"
    if re.search(r"\b(?:backend|back.end)\b",lowered):return "backend"
    return next((domain for pattern,domain in CUSTOM_DOMAINS if re.search(pattern,lowered)),"general-hr")


def focus_catalog(slug, custom="", article=""):
    if article:
        ids=ARTICLE_TRACKS[article]
        source="article-catalog"
    elif custom:
        domain=custom_domain(custom)
        ids=CUSTOM_OPTIONS.get(domain,ROLE_OPTIONS.get(domain,ROLE_OPTIONS["general-hr"]))
        source="custom-general" if domain=="general-hr" else "custom-domain"
    else:
        ids=ROLE_OPTIONS[slug]
        source="role-catalog"
    return {"options":[{"id":key,"label":FOCUS_TRACKS[key][0],"family":FOCUS_TRACKS[key][1]} for key in ids],
            "default_id":ids[0],"source":source}


def families(tracks):
    return list(dict.fromkeys(FOCUS_TRACKS[t][1] for t in tracks))


def focus_description(state, legacy_label):
    return " / ".join(FOCUS_TRACKS[t][0] for t in state.get("focus_tracks", []) if t in FOCUS_TRACKS) or legacy_label
