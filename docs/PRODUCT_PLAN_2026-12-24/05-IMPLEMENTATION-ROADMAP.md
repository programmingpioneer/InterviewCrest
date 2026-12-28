# 05 | Implementation Roadmap
RELEASE: HOLD. Product evidence before further landing redesign.

| Phase | Scope | Exit gate |
|---|---|---|
| 0 Product baseline | This plan: vision, requirements, backend, screens, roadmap | Owner accepts direction; Codex reads plan + current handoff |
| 1 Interview reliability | ROLE-01, SET-01, ROOM-01/02/03. Confirm post-change clock, failure behavior, Data Analyst curated question/rubric set | Physical timer trial, duplicate/reload/device-deny/network fallback tests, reviewed questions |
| 2 Evaluation/report | EVAL-01/02/03, SCORE-01, REP-01, ART-02. Human-rated corpus, versioned criterion/evidence contract, async recovery and recommendations | No fake evidence, calibrated or labeled reference results, pending/unavailable states, retry and race tests; expand role by role |
| 3 Focused UI/UX | Configure -> Live Room -> Quick Score -> Full Report, approved Stitch designs, stable behavior | Actual desktop/mobile/landscape/zoom, keyboard/device states and screenshot proof; no regression |
| 4 Candidate/content | AUTH-01, PROG-01, ART-01/02, ADMIN-01. Actual history/progress and guide mapping; minimum protected publication/RBAC | Owned reports, compatible comparisons, source review, revision/audit and access tests |
| 5 Production foundation | SEC-01, OPS-01. Separate TiDB/worker/Brevo staging design and approval, privacy, quotas, cost/monitoring | Real staging config, migration/concurrency/backup/restore, worker restart, actual mail, independent audit |
| 6 Collaboration and pilot | Clean existing GitHub baseline; approved workflow and staging pilot | Human usability, device limits, calibration/security closure, rollback, explicit owner release |
| 7 Expansion | PLAN-01. CV/JD, Pro/Teams, languages/full-duplex if needed | Separate validation, consent/cost and owner approval |

Phase 1/2 precede structural UI redesign. A concrete small usability fix is fine during reliability work. Avoid another redesign without product need, no new dependencies or infrastructure by default. Active 8777 data and ports 8774-8776 preserved.

## Next bounded task (implementation only after owner directs)
IC-P1-A01: inspect actual Data Analyst question set, rubric and speech lifecycle. Use disposable fixtures. Build human-reviewable cases: correct/partial/wrong/contradiction/keyword stuffing/paraphrase/skipped/non-answer/injection; expected criteria and actual outputs. Reproduce defects then targeted TDD fixes where justified. Verify actual /guest/setup -> /guest/studio/{id} -> /guest/score/{id}, speech-onset deadline, duplicate/retry and ownership. Preserve saved answers, fallback and honest reference score. Report exact changed files, tests, gaps and next decision. No broad rewrite or production changes.
IC-P2-A01 once reviewed corpus agreed: versioned score/evidence contract, agreement vs independent reviewer judgments; then available reviewer categories and guide mapping. Verify immutable persistence before inference, failure and job restart. No model trained/fine-tuned claim or four separate costly calls. Owner review before widening roles.

## Team deliverables
Sufyan: owner, frontend/backend/AI, design and final code approval. Faisal: diagrams, reproducible setup/docs and actual vs target API/data map, reviewed source documentation; small docs PR after baseline approval. Tawssef: demo/QA issues with device/role, steps/actual/expected, usability feedback and authorized outreach; no private candidate data. Existing programmingpioneer/InterviewCrest repo, own branch -> PR -> owner review/merge, main protected. No new repo, invites or pushes now.

## Definition of done and release checklist
Every task: requirement ID, inspect actual code, small change, real entry point + relevant failing states, screenshots if visual, tests actually run, limitations, updated docs and owner review. Local tests not production certification.
- [ ] Reviewed role/question/criteria corpus, agreed validation and honest score labels.
- [ ] Physical voice/device and onset timer tests; account/report ownership.
- [ ] Evidence validation, unavailable states, review retry/restart and race/idempotency.
- [ ] Reviewed content, admin RBAC/audit and retention/deletion policy.
- [ ] Independent scoped security/dependency/secret/abuse audit.
- [ ] TiDB staging migration/concurrency/backup/restore, real Brevo delivery, durable worker, telemetry/load/cost.
- [ ] Human usability, accessibility, supported devices.
- [ ] Owner approves clean baseline, staging demo, rollback and production release.

## Codex next-task handoff (only after coding authorization)
Read docs/PRODUCT_PLAN_2026-12-24/README-START-HERE.md and five linked files, current master handoff, AGENTS.md and actual source. This plan is product direction; current source is implementation truth. Begin only IC-P1-A01. Preserve existing edits and FastAPI, real session/auth/report behavior. Use installed Ponytail, diagnosing-bugs, TDD only as needed; no reinstall or repeated unnecessary scans. Use disposable data; protect active 8777 sessions, ports 8774-8776 untouched. No push/deploy/production migration. Report precise findings, files, actual tests, remaining risks and proposed next step. RELEASE HOLD.
