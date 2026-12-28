# Article-linked practice scoring — 2026-12-25

RELEASE HOLD. Owner requested staging be held. No new provider/database/production resources, no GitHub push/deployment. Local server on 8777; existing preview database backed up and retained.

## Product flow
Articles (eight guides) -> specific article -> Configure with selected article and a suitable default role (Software Engineer for system/code guides; General Interview for communication/behavior). Role and experience remain context; article controls questions. Quick 1/5-minute options use 3 topic-specific questions and remain the default on article links. Full 15-minute option uses 7 topic main questions, 5 answer-aware follow-ups chosen from two prewritten alternatives, and 2 unscored closing reflections. All twelve main/follow-up slots use versioned, frozen reference checks; article-specific choices never use a role's unrelated rubric. The article title appears in the score/report focus, and retry and article links preserve the source guide. Existing role-only plans and theme unchanged.

The three Interview Essentials articles now have separate lesson checklists, prompts and tips rather than an identical generic outline. Article plans:
- STAR Method & Trade-offs
- Handling Team Conflict
- Caching & Stampedes
- Production API Bottlenecks
- Encapsulation & Access Control
- Five common mistakes
- Clear contribution wording
- Improve your next answer.

The optional local model selects a server-provided transcript excerpt for coaching; it cannot replace article questions, alter numerical reference coverage or invent a grade. Numeric coverage is conservative explicit reference-point detection, not calibrated semantic correctness/hiring suitability. Prior stored sessions are not regraded, and article score comparisons require matching plan/rubric identity.

## Files
app/modules/evaluation/article_reference_rules.py; app/modules/interviews/article_interview.py, full_interview.py, guest.py, guest_content.py, guest_routes.py; app/integrations/guest_agents.py; app/templates/guest-setup.html; app/static/guest-preflight.js; tests/test_article_reference_flow.py, test_guest_interviews.py, test_extended_reference.py.

## Local verification
- 8 plans x 17 distinct prompt/rubric variants = 136. Each verified against 6 authored fixture conditions (full, both single-criterion answers, contradicted, unrelated and instruction-injection), 816 cases, plus targeted data-freshness/mutable-reference checks. Exact transcript excerpts asserted; authored examples are not independent calibration.
- All eight Quick Practice API journeys accepted expected full-reference synthetic answers; full Caching API 14-turn journey scored all 12 slots and preserved report ID after signup/verification/login with correct source and retry links.
- 215 Python tests pass, no failures/errors; JS syntax checked. Browser verification recorded below.
- No production or staging activation, no physical-device claim. Independent domain review, broad natural paraphrases and real device validation are still required.

## Browser evidence
- All eight real article links opened their own setup with preselected role and default Quick Practice. 96 responsive checks across article catalog, each reader and setup, Quick Score, signup/OTP/login, Full Report, History and Settings; no horizontal overflow/page errors.
- Simulated Caching full voice trial saved all 14 answers. Twelve assessed answers included 100, 50 and 0 per-question reference outcomes; aggregate 88/100 matched the expected synthetic fixture. Signup/OTP/login returned to the exact original private report, article link and repeated practice remained relevant, logout denied report access.
- Actual Ollama: two valid optional exact-excerpt coaching suggestions accepted; remaining answers retained immediate curated reference guidance. No pending reviews at final check. Score remained 88 and database integrity was OK. Local preview on 8777; port 8774 untouched.
