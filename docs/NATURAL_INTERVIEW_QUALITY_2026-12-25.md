# Natural-answer and interviewer quality pass — 2026-12-25

Release HOLD. Staging and production unchanged. Local preview http://localhost:8777/guest/setup.

## Independent spoken-style reference checks
Five cross-reviews authored new natural answers from actual prompts and reference labels before inspecting existing regex examples. These are synthetic, not real candidate data or a human-calibrated held-out benchmark after tuning.

| Scope | Original exact expected-criterion agreement | Final with extra adversarial cases |
|---|---:|---:|
| Data Analyst + Software Engineer | 15/36 raw (16/36 after one expectation correction) | 37/38 |
| Frontend + Backend | 16/46 raw (17/46 after one expectation correction) | 50/50 |
| Business + People six roles | 7/30 | 30/30 |
| Data Scientist, Financial Analyst, Behavioral | 9/38 | 38/38 |
| All eight articles | 16/51 | 53/53 |
| Total | 63/201 raw; 65/201 adjusted | 208/209 |

The one documented miss is a Data Analyst follow-up using an ambiguous ordinal reference without a stated antecedent; it remains conservatively uncredited. Eight extra adversarial cases passed. Generalized recognizable conversational phrases and contradiction checks; the 1,147 role and 816 article authored fixture checks still pass, exact evidence preserved. Do not interpret these tuned engineering cases as 99% real-world scoring accuracy.

Core technical reference matcher versions for Data Analyst, Software Engineer, Frontend and Backend bumped to v4 for changed behavior. Extended engine v2 supports bounded exact word-boundary evidence windows for long punctuation-free transcripts and narrowly scoped explicit valid negated predicates (e.g., negative quantity invariant), while other denial and full-answer contradiction veto remain active. Version v1 frozen question behavior remains supported; new probe plans freeze their version too. Already stored scores are not regraded; different rubric versions/selected branches are excluded from comparisons.

## Coaching and voice
- Baseline actual local Qwen 1.5B on seven eligible novel synthetic answers: only one accepted free-text suggestion; it frequently restated technical answers or produced truncated prose. An eighth injection answer was not sent.
- New model selects the exact server-provided excerpt index and a bounded coaching action, never unrestricted feedback prose. The server renders a short natural communication tip with a concrete missing reference point when available. Numerical coverage cannot change. The same seven eligible samples returned seven accepted choices, injection skipped again; aggregate probe time about 51s -> 30s (single laptop lab, not production latency or semantic accuracy). Safe curated guidance remains if model is unavailable.
- Spoken opening and short neutral transitions on selected follow-ups are separate from the scored question, never interpolate transcript text. Repeating a question omits its greeting/transition. Answer countdown stays speech-triggered and playback lease remains exclusive. No question count/duration or UI theme change.

## Verification
225 Python tests passed, including the new natural case corpora, compatibility and coaching/transition tests. Seven Node fixture files passed, including silent mocked local playback and repeat transitions. Browser natural trial evidence recorded below.

Files: evaluation versioned reference modules, extended_reference.py, article_reference_rules.py, full_coaching.py; app/integrations/guest_agents.py; guest/full_interview/article_interview/guest_progress/guest_routes; guest.js, voice-playback.js and guest templates; new natural answer regression tests and test_interviewer_transitions.py / scripts/test_guest_voice_intro.cjs.

Pending: actual physical speaking and listening trial on user phone and laptop (browser simulation does not prove hardware); independent human rubric review and more novel unseen paraphrases. No production deployment.

## Actual preview browser result
- Full Frontend 14-turn simulated speech trial used ten independent natural-corpus answers, two additional practice answers and two closing reflections. Expected and saved score 78/100 across twelve assessed slots, including partial credit and zero-credit cases. Questions and their neutral spoken prefixes were checked separately on each simulated playback; speech onset starts the existing timer. Repeated question omits prefix in Node fixture. Same owned report opened after login; 50 responsive checks across setup, room, score, report and history, no page errors. Not physical audio playback/recognition confirmation.
- Local Ollama chose eleven validated coaching suggestions during the trial; pending reviews zero. Exact persisted rubric versions extended-reference-v2 and web-developer-reference-v4. DB integrity OK; existing disposable preview DB backed up, server running on 8777 and 8774 untouched. Nothing pushed or deployed.
