# InterviewCrest threat model (initial local review)

Status: RELEASE HOLD. Scope: current guest-first FastAPI app, authenticated account/report endpoints, legacy connected routes and in-process local AI adapter. This is not an exhaustive independent audit or a production certification.

## Assets and principals
- Candidate email, password digest, verification/reset challenges and session/guest bearer cookies.
- Private captured transcripts, reference-score evidence, local coaching, report ownership and saved history.
- Availability and cost of model inference, database, account endpoints and eventual email service.
- Anonymous visitor, guest browser, verified candidate, admin, background model and external client. A malicious client can craft requests, replay IDs, supply hostile transcript content, abandon calls or race actions. The local model output is untrusted. A compromised laptop/host or database administrator is outside current local guarantees.

## Trust boundaries and checks
- Browser to app: exact allowed origin for state changes, trusted host, bounded received and declared JSON bytes for all API mutations, no-store on private/auth/API responses, CSP/frame denial and cookie restrictions.
- Guest to account: high-entropy cookie plus server digest, server-side ownership, one atomic claim to verified user; cross-account/replayed IDs cannot access or claim. Logout clears both cookies. A shared browser is not an identity; guest token lifetime and expiry cleanup are bounded.
- Auth lifecycle: opaque uniform challenge handles, expiring and attempt-limited OTP, new unverified registration invalidates the prior challenge and requires fresh mailbox proof, verified credentials cannot be overwritten. Login rechecks password digest after verification; reset token failures avoid expensive hashing; validation errors do not echo credentials.
- Model to application: candidate transcript and provider responses are data; reference score immutable by model, exact curated evidence, no arbitrary tools, capped input and retries; saved answer before optional inference, lease/deadline/CAS checks, fallback and cleanup.
- Persistence: local disposable SQLite only, foreign keys, bounded recovery and deletion of expired unclaimed rows without deleting claimed or fresh rows. Production database URL must use explicit TLS MySQL-compatible configuration; no production SQLite fallback.
- Dependency and history: public package/version advisory scan, tracked-file and reachable-history secret-pattern screening; neither proves absence of any vulnerability or secret.

## Deployment-specific threats still open
- Shared/distributed quotas, real SMTP/Brevo sender flow and durable worker/queue, persistent application/OTP secret and verifier lifecycle across instances, proxy trust and TLS including HTTPS-only cookies/HSTS; email timing and targeted repeated-registration nuisance.
- TiDB transaction isolation/concurrent update/claim, migrations, backups/restore, load/restart/failover on actual staging infrastructure; no production credentials checked here.
- Restrict development preview/static admin assets and build a real production application factory before deployment. Admin functionality still preview/foundation only. Review data retention policy, access/deletion/export, monitoring and safe logging. No independent all-route audit or human-calibrated assessment reached.
