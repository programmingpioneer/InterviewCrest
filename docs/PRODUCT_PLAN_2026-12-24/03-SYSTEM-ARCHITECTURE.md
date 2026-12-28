# 03 | System Architecture
RELEASE: HOLD. Preserve modular FastAPI application; no rewrite.

| Layer | Current local | Target / gate |
|---|---|---|
| Frontend | Server-rendered HTML/CSS/JS | Same stack, scoped components |
| Backend | FastAPI, SQLAlchemy, Alembic | Modular monolith, stable API, ownership |
| DB | Disposable SQLite | TiDB staging TLS, migrations/concurrency/backup/restore |
| Voice | Browser English recognition/synthesis; optional camera | Verify actual supported devices, separate approved provider adapter if necessary |
| AI | Ollama Qwen2.5:1.5b, curated fallback | Validated interchangeable provider, schemas, timeouts, budget |
| Jobs | Local review leases and revision-safe merge | Durable transactional DB job/outbox and separate worker; no extra queue by default |
| Mail | Simulated local OTP | Brevo staging after approval |
| Assets | Local | R2 private only for real storage need and approved data policy |
| Hosting | 8777 disposable preview | Staging then production approval |

## Layers and flow

    Browser UI / local speech transcript / local optional camera
                               |
                            FastAPI
          Auth + Ownership --- Interview Engine --- Catalog
                               |                       |
                       SQLAlchemy DB             role/question/article
                               |
             saved answer -> durable job -> bounded worker
                               |             |
                         report service <- evaluator -> model adapter
                               |
                         Score / Report / History

Browser captures text and plays questions. Local Ollama is text inference, not speech recognition/TTS. No raw audio/camera upload currently. Send minimal question/rubric/transcript only. No media/session request on landing. Protected admin updates catalog through reviewed publication and audit.

## Current source map
app/connected_web.py and app/local_app.py: router composition; public_pages.py, seo.py and page_errors.py. app/modules/interviews/guest_routes.py: guest pages/API; guest.py: guest ownership, server clock, persistence, coverage, review lease and merge; guest_content.py: curated article/question bank. app/integrations/guest_agents.py: structured local follow-up, accuracy and clarity; ai_provider.py and mail.py. app/modules/auth/router.py/recovery: auth and OTP, users: account. Other interview/evaluation/learning modules retain historical paths. app/modules/admin/router.py currently access gate, not full admin CRUD. app/db/models.py and migrations are schema authority.

## State/API
    Configure -> readiness -> create/begin -> question playback
    -> awaiting speech -> turn-start -> answer countdown
    -> capture -> persist exactly once -> next question
    -> End/final -> Quick Score -> optional account claim -> owned report

Existing /api/v1/guest-interviews: POST create, GET /{id}, POST /{id}/begin, /turn-start, /answer, /skip, /finish, /claim. Read actual Pydantic schema; no duplicate API. Validate owner, role, index, timing/input bounds; repeated clock starts must not extend. Save answer and revision before next question. Model never holds transaction or silently changes displayed question. Idempotent retry same turn, show error until server ack. Reload uses current persisted state, no clock reset. Silence with no transcript skips; mic failure preserves existing text and offers retry/skip/end. Devices stop on leaving/end. Early end may be unscored.

## Data ownership and model
Current schema includes users, auth_sessions, otp_challenges, interview_categories, guest_interviews (serialized state + revision/expiry), interview_sessions, interview_turns, evaluations, question_bank, articles, learning question/revision/publication and progress, saved guides, usage ledger/audit events/AI jobs. Existing models don't prove all features live. Target logical records (map to existing schema first):
| Record | Necessary invariant |
|---|---|
| Role | stable ID/slug, reviewed/enabled, level/focus |
| Question revision | immutable prompt and role/level/focus, criterion IDs, examples, source/review/publication |
| Session | guest digest/account owner, role/level/focus/article, timing policy, state/revision/expiry |
| Turn | unique session+index, immutable question revision, actual transcript or explicit skip, measured timing if available |
| Review | turn+rubric version, criterion judgments, exact evidence, source/status/provider version |
| Job | unique turn+review version, lease token/expiry, attempts, next retry, terminal state |
| Article revision | slug, source-reviewed content, criterion/practice mapping, publication version |
| Report/history | owned session pointer, score compatibility, real comparable results |
| Usage/audit | aggregate operational count and authorized action only; redact candidate data/secrets |

Unclaimed report authorized by guest token digest, current 24h expiration. Claim requires original guest cookie + authenticated account and transactional one-time mapping to saved session. ID alone not authorization. Existing cleanup on new session; production periodic retention and account-deletion policy needed. Before TiDB: inspect actual Alembic revisions/constraints, TLS, concurrency/transaction retries, schema/index compatibility and staging backup/restore. Never production SQLite fallback.

## Evaluation contract
Existing score_for rounds 100 * matched / total assessed criteria over reviewed saved answers, or null when zero. Label reference/AI/combined coverage. Keyword matching can miss paraphrases or score contradiction. Display source, denominator, pending/unreviewed count, skip. Provisional score may update asynchronously, never claim hiring readiness or definitive factual correctness.

Four feedback categories, not four model calls by default:
- Technical/accuracy: role/question relevance and correctness; reference coverage first, calibrated semantics later.
- Structure: logical, direct response; STAR when appropriate (not required for technical).
- Evidence: specific transcript-supported reasoning/actions/examples/trade-offs, no invented facts.
- Delivery: observed duration/word or filler counts/pauses only when reliable; explicitly unavailable if not measured. No emotion, personality, confidence or face/hiring judgement.

Proposed structured output per turn: question revision, rubric version, status, source, criterion ID + detected/incorrect/unknown + exact quote, category observation + suggestion + unavailable reason, article recommendation key. Validate enums, lengths, ranges, question/criterion identity, exact excerpt, duplicate evidence, prompt injection and credential requests. Model cannot supply definitive score without calibrated rubric. No evidence -> no fabricated finding. Keep deterministic fallback. Compare only compatible scores. Use verified article mapping or neutral catalog.

## Worker/security/operations
Current persisted review leases, max 3 retries, revision-safe merge. Target transactional job enqueue at answer save, separate worker leasing, bounded attempts/backoff, idempotent merge by turn/version, recover after restart. Slow model must not delay next question; fallback curated question and reference result. DB failure must never falsely say saved; email failure neutral/bounded retry. Measure staging baseline, propose save/next-question p95 <=1s under measured representative load, never claim before test. Monitor API/DB/job errors/backlog and costs. No extra queue or service without need.

Server-side ownership every record access/write. Secure HttpOnly SameSite cookies, session revocation, CSRF protection, strict CORS/host, rate limits across instances, OTP keyed digest/expiry/attempt cap/atomic consumption/neutral recovery. Real email staging. No secrets/OTP/transcripts in logs. Untrusted transcript/model output validated and escaped. Least-privilege individual admin roles, versioned publication/audit. No raw recordings/CV in MVP. Retention/deletion and privacy review, dependency and independent scoped security audit, backup restore, staging load/abuse and rollback before release. No production changes approved here.
