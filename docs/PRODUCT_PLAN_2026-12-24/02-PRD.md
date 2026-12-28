# 02 | Product Requirements
Planning contract; RELEASE: HOLD. L local verified, P partial/validation pending, N planned.

| ID | Requirement / Priority | State | Acceptance |
|---|---|---|---|
| PUB-01 | Home, Start Practice, role entry, how it works, articles/help/login | L | Real destinations; navbar reflects actual auth |
| ROLE-01 | Search supported role, quick picks, level, focus, 1/5-minute answer budget | L | Exact valid ID/context; unsupported role blocked |
| SET-01 | English mic/speaker & optional camera readiness | L/P | Denial/unsupported/retry states; no device request on home |
| ROOM-01 | Voice-first question, captions, response timer, mute/camera/end | L | Onset starts clock; playback/thinking excluded; no mandatory typing |
| ROOM-02 | Save each turn once, silence/deadline/manual submit | L/P | Retry/reload/stale index/duplicate tests preserve answers; silence skips |
| ROOM-03 | Relevant safe role-specific questions | P | Human-reviewed set; reject credential requests; curated fallback |
| EVAL-01 | Honest reference criteria, evidence and missing details | P | Correct/partial/wrong/contradictory answers reviewed; coverage not correctness |
| EVAL-02 | Technical, Structure, Evidence, Delivery observations | P | Exact evidence, unmeasured unavailable, no fake scores |
| EVAL-03 | Background review failure/recovery | P | Timeout leaves transcript/reference result; bounded retry, no stale merge |
| SCORE-01 | Quick Score before signup | L/P | Label source, denominator, answered/skipped/pending, null if none assessed |
| AUTH-01 | Optional signup/OTP/login/recovery; report return | L/P | Local tested; staging real mail, expiry/replay/abuse and account isolation |
| REP-01 | Private full report, transcript, breakdown, next steps | L/P | One owned claim, cross-account access denied, status-only refresh |
| PROG-01 | Actual history and comparable improvement | P | Same role/level/focus/rubric; incompatible attempts labeled |
| ART-01 | Eight short guides, search and contextual practice | L/P | Correct links, reviewed source/criteria; no fabricated content |
| ART-02 | Missing criterion -> relevant guide | P | Stable verified mapping; neutral catalog if no match |
| ADMIN-01 | Pre-launch role/question/article versioned publication | P/N | Individual RBAC, protected mutations, audit/revert; no fake metrics |
| SEC-01 | Pre-launch security/privacy/abuse/retention | P | Independent scoped audit, staging negative tests, no secrets exposed |
| OPS-01 | Pre-launch durable jobs, database, backups, monitoring | P/N | Lease restart, rollback, synthetic load, operational recovery |
| UX-01 | Responsive accessible task-first interface | L/P | 9 widths, landscape, 200% zoom, keyboard, reduced motion, human/physical review |
| PLAN-01 | Later Pro, Teams, CV/JD, broader languages/cloud voice | N | New scope, cost, consent and owner approvals |

## Product rules
Guest first; no forced signup before Quick Score. Preserve historical role/topic session/report links, do not revive separate competing public Learning Hub or standalone Text Interview. Signed-in users can start same practice. Current 3 questions: 1 minute = 3 x 20-second response windows; 5 minutes = 3 x 100-second windows. Thinking/playback excluded, bounded wait current 120 seconds per question, elapsed time may exceed answer budget. Server owns time. Silence/device failure is skipped, not a bad answer. On failed mic preserve captured transcript and saved answers, retry/skip/end; accessibility alternatives need separate decision. Camera optional, local framing only. No face/emotion/hiring suitability scoring.

Score label source reference/AI/combined rubric coverage; null if no assessed criteria. No score invented for silence. Reference coverage is not proven correctness. No fabricated quotes/categories. Pending/unavailable clearly labeled. Unclaimed guest retention currently 24h; report claim verifies original cookie and authenticated account; production retention/deletion decision needed.

## Evaluation acceptance
Data Analyst pilot using reviewed COUNT example and broader case corpus: correct, partial, wrong, contradictory/keyword-stuffed, paraphrased, vague, skipped, non-answer, prompt injection. Two reviewers establish expected criterion judgments and evidence, agree numerical agreement/false-positive targets before pilot, then compare actual outputs. Expand to Software Engineer and Customer Support, then role by role. If semantic calibration insufficient, keep clearly labeled reference coverage. No claims of four separate models or validated full-duplex speech. No coding, migration, paid provider or deployment authorized by this plan.
