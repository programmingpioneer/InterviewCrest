# Software Engineer reference quality v3
RELEASE HOLD. Locally verified engineering baseline, not human-calibrated semantic scoring.

The previous detector gave 100 to a list of Git keywords and to an answer permitting invalid negative seats. New Software Engineer role sessions (balanced, technical, scenario, no article) use separate versioned reference criteria:
1. Encapsulation / invariant: reject negative quantity, validate before mutation, preserve inventory.
2. Boundary testing: test 80, expected inclusive acceptance, assert the expected result.
3. Regression isolation: identify passing/failing commits, use bisect, reproduce with a regression test.

Files: app/modules/evaluation/software_engineer_reference.py, claim_evidence.py (shared pure matching helpers), app/modules/interviews/guest_content.py and guest.py, app/integrations/guest_agents.py. New rubric version software-engineer-reference-v3 retains exact transcript evidence and grounded tips. Existing sessions, Data Analyst v3, behavior/article practice and other roles are unchanged. Response-aware authored transitions do not wait on model inference. Model follow-ups must be role-relevant and satisfy the existing safety, evidence, and novelty gates.

Verification:
- 29 synthetic engineering fixture cases in SOFTWARE_ENGINEER_COVERAGE_CORPUS.json; includes correct, partial, wrong, contradiction, paraphrase, token list, non-answer, injection and holdout probes. All pass.
- 152 regression tests: no failures/errors. Actual loopback browser simulated speech for all three questions: wrong negative-seat answer 0/100, correct boundary and Git answers 100/100 each; aggregate reference coverage 67/100. Same signed-in Full Report and history preserved. Latest approved Editorial UI unchanged.
- Real local Qwen probe SOFTWARE_ENGINEER_LOCAL_MODEL_PROBE.json: 11.41s, reference score 33, grounded tip preserved, unverified generated follow-up rejected; clarity evidence unavailable. No false claim of model fine-tuning or independent semantic calibration.
- 8777 restarted only after zero active sessions/pending jobs and verified disposable DB backup. Existing records preserved. No push or deployment.

Next: independent reviewer agreement and held-out corpus, then Frontend and Backend role coverage; compare only compatible rubric versions in progress tracking.
