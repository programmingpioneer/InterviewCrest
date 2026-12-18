# Database design
Status: conceptual, no DDL approved
Entities: users, auth_sessions, otp_challenges, interview_sessions, interview_turns, evaluations, articles, question_bank, audit_events, usage_ledger.
Unique normalized email; foreign keys and indexed owner/status/time; unique session turn sequence and evaluation per session/version. Store UTC timestamps. Use transactions for quota and completion. Define retention and deletion before launch. Validate TiDB compatibility before migrations.

## AI question jobs
P06-A8.1 adds ai_question_jobs with unique session/sequence, provider/model labels, context digest, single atomic claim, ready output and terminal failed/uncertain states. Jobs do not duplicate raw transcripts. Internal only; no provider dispatch or automatic publication yet. Migration 0003 is disposable SQLite rehearsal only; TiDB compatibility, durable quota and session mode isolation required before activation.

P06-A8.2: migration 0004 adds adaptive_interviews, primary key and cascading foreign key session_id, provider/model configuration. Existing session rows remain scripted without a mode marker. Rehearsed on disposable SQLite only. Downgrade is guarded against existing adaptive rows.

P06-A9.1: migration 0005 adds ai_evaluation_jobs keyed by session_id with cascading FK, status/claim/rubric constraints, provider/model labels, context digest and status/claimed timestamp index. Disposable SQLite migration rehearsal only. Downgrade refuses existing job records.

## Learning/live blueprint extension
IC-INTERVIEW-LEARNING-LIVE-2026-01.md defines planned nested topics, reviewed revisions/source records, saved questions, user progress and compatible session context. A11 must inspect existing schema through migration 0005 and plan constraints/indexes/retention before any new DDL. Current database tests use disposable SQLite; MySQL/TiDB target compatibility remains unverified.

P06-A12.1: additive migration 0006 learning_topics, same-category composite parent foreign key, category-scoped unique slug and deterministic child ordering. Guard nonempty downgrade. Creation-only internal service validates ancestors and depth; no direct SQL cycle guarantee. Disposable SQLite migration rehearsal passed; no MySQL/TiDB DDL. See LEARNING_HUB.md.

P06-A13.1: migration 0007 adds reviewed learning question identities, composite-key revisions and source records, and a single current publication pointer. Guarded nonempty downgrade; existing topics/legacy question_bank preserved. SQLite-only rehearsal; no real DB seed or migration. See LEARNING_HUB.md.

A14.2.1 migration 0008: saved_learning_questions (owner/question PK), studied_learning_questions (owner/question PK, composite revision FK). User cascade and nonempty downgrade guard; no migration outside disposable SQLite. 23 application tables.
