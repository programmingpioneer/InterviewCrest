# IC-P1-A01 ? Data Analyst reference quality
Status: locally verified engineering baseline; RELEASE HOLD; independent human calibration pending.

## Why
The legacy term detector could give keyword-only SQL answers 100/100 and reversed COUNT semantics 67/100. It also stored normalized snippets rather than original transcript passages. New Data Analyst role questions (balanced, technical, scenario; not article or behavioral) now have independently versioned reference checks.

## Implementation
- app/modules/evaluation/data_analyst_reference.py: three concise role questions, conservative explicit-claim checks, original transcript excerpts and per-criterion improvement tips.
- app/modules/interviews/guest_content.py and guest.py: version marker on new questions; legacy saved sessions and other role/article rules remain unchanged. Candidate-dependent next question uses an authored domain variant without waiting for inference.
- app/integrations/guest_agents.py: screen repeated/planned, off-topic, credential-soliciting and non-answer follow-up suggestions; reject negated, fabricated, short or overlapping model evidence; unverified model tips cannot overwrite grounded reference guidance.
- app/modules/interviews/guest_routes.py: a returned but unverified domain review can finish with existing reference feedback, while transport failures remain retryable.
- tests/test_guest_data_analyst_coverage.py, tests/test_guest_interviews.py: domain corpus, guardrail, immutability and actual session API verification.
- docs/DATA_ANALYST_COVERAGE_CORPUS.json: 28 proposed synthetic answer fixtures with expected criterion indices. Not a human-rated benchmark.

## Evidence
Initial 23 proposed cases: 20 failures with original detector. Expanded 28/28 pass after changes; 148 Python regression tests passed.
Real loopback browser with simulated speech, local Ollama enabled, 1-minute Data Analyst:
- Partial COUNT answer: 67/100, exact original evidence and omitted-missing-score feedback.
- Next question adapted immediately; correct join answer: 100/100.
- Captured answer to next question: 3.37 and 3.60 seconds including the required three-second silence window.
- Quick Score opened in 1.20 seconds, and the account login opened the exact same owned full report.
- Background reviews completed without overwriting either reference score; model did not supply verified clarity evidence or a valid replacement follow-up. No fabricated AI scores.
- Preview restarted at localhost:8777 after checking zero active calls/pending jobs; existing disposable SQLite data backed up with integrity check. All prior records retained. UI design unchanged.

The first actual Qwen 2.5 1.5B probe (docs/DATA_ANALYST_LOCAL_MODEL_PROBE.json) returned a repeated question or empty criteria, and one misleading DISTINCT tip. Current validation and authored guidance correctly fail safe. This is deterministic reference coverage, NOT a validated semantic assessment or model fine-tuning.

## Next
Have two independent reviewers review a held-out answer corpus, including legitimate unusual paraphrases, partial contradictions, and diverse spoken transcription. Measure precision/recall and reviewer agreement before claiming calibrated scores or expanding to other roles. More nuanced model judging must pass the evidence contract; never silently replace reference results. Real physical microphone trial after this change remains user-side. Keep UI locked, no push/deploy, no additional resources.
