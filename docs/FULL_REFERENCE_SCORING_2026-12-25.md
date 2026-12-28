# Extended full-interview reference scoring — 2026-12-25

Release: HOLD. Local preview: http://localhost:8777/guest/setup.

## Scope and scoring
- All 12 role plans in balanced, technical, scenario and behavioral focus now assess all 7 main and 5 selected follow-up questions in 15-minute Full Interview. Two closing reflections remain unscored. Existing 1/5-minute Quick Practice and article-specific questions are unchanged; article-linked Full Interview retains three core reference grades and nine qualitative coaching turns rather than applying unrelated role criteria.
- Extended reference rules version: extended-reference-v1. 209 distinct prompt/rubric variants include both possible branches for five followups, four extra main questions, and upgraded original core questions for previously legacy-scored roles and the shared behavioral plan. Four existing v3 technical roles preserve their original core rubrics. Behavioral checks reflect concrete actions, choices and outcomes, not personality or suitability.
- Rubric specifications, selected branch and exact evidence are persisted with the server-owned session. Scenario rotations use original source rubric identity. Existing sessions are not rescored. Unknown rules fail closed. The score is matched reference points / available points; timed-out assessed slots receive zero coverage; early-ended attempts explicitly show partial coverage. A completed full role plan has twelve assessed slots, not fourteen.
- Each assessed answer provides actual rubric evidence, missing reference points and a curated practice outline. Deterministic rules are conservative and may miss valid paraphrases. They are not calibrated semantic accuracy, hiring readiness, emotion detection or certification. Medical Officer rules are administrative and nonclinical.
- Optional Qwen Ollama feedback is separate: the server now gives exact transcript excerpt candidates, the model selects a candidate index and suggests one concise communication improvement. Unsafe, out-of-range, unsupported outputs fall back to immediate curated coaching. Model cannot change reference scores. Existing background jobs/recovery remain.
- History compares same role/focus/duration/ordered selected scored branches and scoring versions, with no cross-version or cross-role average. No comparison of new 12-slot grades to older 3-slot grades.

## Engineering evidence
- 209 specifications, 1,147 authored synthetic fixtures (full, partial, unrelated, negation, contradiction and adversarial where appropriate) passed with exact excerpts. Specs by role: Data Analyst 14, Software Engineer 14, Frontend 14, Backend 14; Data Scientist, Financial Analyst, Civil Engineer, Product Manager, Sales Executive, Customer Support, Medical Officer, General HR each 17; shared behavioral 17.
- 180 Python regression tests passed, including corpus validation and all 48 role/focus plan combinations.
- 209 maximum-length transcript probes completed in 7.251s aggregate on the laptop during other testing (not a production benchmark).
- Actual browser QA: Frontend synthetic 14-turn voice session saved all 14; 12 assessed reference results included 100, 50 and 0 per-question outcomes, yielding 89/100 aggregate exact expected coverage. Same owned report after sign-in; 30 responsive layout checks across Quick Score, Full Report and History, zero browser page errors. The mock voice test is not a physical device trial.
- Local Ollama accepted 9 exact-excerpt coaching suggestions in the synthetic session, remaining turns retained curated guidance, pending jobs zero, reference coverage stayed 89. This is an observed acceptance count, not an independently calibrated accuracy rate.
- Read-only comparison of the saved QA state with an identical synthetic repeat gives 89/100, zero point change. Differently selected scored follow-up branches are excluded from history comparisons.
- Existing preview database retained; backup integrity verified. Port 8774 untouched. No GitHub push, production write, deployment, or schema change.

## Files
app/modules/evaluation/extended_reference.py and extended_*_rules.py, full_coaching.py; app/modules/interviews/full_interview.py, guest.py, guest_routes.py, guest_progress.py; app/integrations/guest_agents.py; app/templates/guest-report.html; tests/test_extended_reference.py, test_guest_full_coaching.py, test_guest_full_interview.py, test_guest_progress.py.

## Remaining
Independent human rubric calibration and broader natural paraphrase corpus; physical real voice trial; article-specific full scoring; production security and reliability remain release blockers.
