# InterviewCrest production readiness — local pass, 2026-12-25

**RELEASE HOLD.** Local preview remains http://localhost:8777/. This pass does not authorize production release. No GitHub push, production access, deployment, invitation, new cloud resources or port 8774 changes. Existing preview SQLite backed up and integrity checked; current server continues on 8777.

## Confirmed local defects and fixes
1. Guest AI review rows could keep expired/orphan markers indefinitely and a provider exception could merge partial mutated state on final attempt. Added CAS lease/deadline gates, cleanup and bounded retry/backoff/fallback; no provider-held DB transaction; reference score immutable; startup cleanup even when no model configured. Lifecycle expiry cleanup is independent of new traffic and deletes expired unclaimed rows in bounded batches, never claimed/fresh rows.
2. Registration handler returned different challenge shape/sequential ID for eligible users. Uniform opaque handles and indistinguishable response shape for real and decoy challenges; no claim of indistinguishable timing. Legitimate mailbox owner can replace abandoned unverified credentials with a fresh challenge; same user row transaction protects against verify-vs-renew race and verified accounts remain immutable.
3. Login/password-reset race fenced by rechecking stored digest; invalid reset tokens avoid expensive password hashing. Auth validation errors redact password, OTP and reset-token input. Logout revokes current session and clears the guest cookie.
4. Existing guest attempt replay could silently disregard requested live AI consent; both normal idempotent return and insert-race path now enforce immutable full effective/requested setup including live AI.
5. API body size cap previously covered auth/guest POST only. All current small JSON API mutations now enforce declared and streamed cap; strict origin parser rejects empty/malformed userinfo and denial response retains security headers. Local adapter rejects non-loopback origins, foreign Host and production mode.
6. Settings injected a reference to retired dashboard.js; added dedicated fallback session JS and retained existing parity UI. No layout redesign.

## Verification (synthetic only)
- 210 Python regression tests, zero failures/errors; 6 Node fixture files passed.
- 13 added durable recovery/retention cases plus existing guest tests (38/38 in focused run), including fresh app restart with no configured model and expired-unclaimed cleanup.
- 10 guest security cases passed: ownership and concurrent claims, revoked/expired credentials, CSRF/origin, size and validation boundaries, HTML escaping/CSP/no-store, creation rate caps, consent replay, logout privacy.
- Full simulated voice browser trial saved all fourteen responses, expected 89/100 from twelve reference-assessed slots. Fresh disposable signup -> opaque OTP -> sign-in -> same owned report -> history -> settings logout; old report returns 404 after logout and neither cookie remains. 70 mobile/desktop/landscape layout checks across score, auth steps, report, history and settings; no browser page errors. Eight accepted optional AI coaching responses and zero pending jobs when checked; not real mic/speaker or semantic accuracy certification.
- Dependency coverage: 48 public Python package/version pairs queried against OSV querybatch; ten advisory IDs (five GHSA/PYSEC pairs) matched pip 25.3, no application package matches. Project .venv pip only upgraded to 26.3.1 from official wheel after SHA256 verification, no dependencies changed. Requery 48 packages: zero advisory matches; pip check no broken requirements. See DEPENDENCY_ADVISORIES_2026-12-25.json and https://google.github.io/osv.dev/post-v1-querybatch/. No known matches is not proof of security.
- Secret-pattern screen of current active source/docs and the single reachable Git commit identified only the synthetic test DB URL; tracked sensitive-looking filename was .env.v2.example. No raw secret values printed. This is pattern-based, not an exhaustive secret-rotation assurance.

## Performance measurements
- Bounded compiled regex cache (4,096 entries) preserves fixture parity. Alternating-role plan creation median 23.52 ms -> 0.24 ms (cold compilation still required); typical scoring median 0.218 -> 0.212 ms.
- Disposable in-process SQLite post-cache HTTP medians/p95: start 15.21/15.71 ms; answer 16.06/19.31 ms; report 8.65/9.70 ms; six-session history 10.54/11.45 ms. Not external network, production DB/load or model latency.
- Three cold localhost mobile-sized headless Edge runs per route: median LCP home 392 ms, setup 308 ms; transferred about 338 KB / 346 KB. No throttling and no production/Web Vitals guarantee. Static asset conditional requests returned 304; compression/versioned cache, logo optimization and large-history pagination remain candidates for staging.

## Remaining release gates (do not provision without owner direction)
- Production/staging runtime adapter not wired; explicitly restrict/remove legacy preview/admin static assets; configure HTTPS and trusted proxy, production secret material, durable distributed rate limits/AI quotas and model/background worker across multiple processes. Do not use test mailer or disposable SQLite in production.
- TiDB staging: provision/approve exact isolated environment, TLS CA, least-privilege app account, explicit migrations and backup/restore rehearsal; verify row-lock races, guest claim, OTP replacement and worker recovery on actual engine. No DocoDive resources reused.
- Brevo staging: verify sender/domain and mailbox ownership flow, async mail queue, error/retry behavior, timing/privacy controls; real OTP delivery not available in local test adapter.
- Physical browser/device trial and real network/production load, safe logging and privacy retention/delete policy; independent rubric calibration.
- Installed security-audit advisor estimates a comprehensive all-unit + lifecycle + cross-unit review about 120 agent processes / 2.3 hours at medium effort, requires disposable isolation. This local pass targeted high-value paths and reproduced defects; it is NOT the exhaustive full audit. Obtain explicit approval of cost/sandbox before running the large review.

See THREAT_MODEL.md. Next step: staging acceptance plan, not production deploy.
