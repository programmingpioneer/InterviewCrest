# InterviewCrest Phase 2 - hosted turn-based voice
Date: 2026-12-28. Release: HOLD. Local source only. No push, deploy, real provider activation, paid service, or production data changes.

## Implementation and contract
- Existing FastAPI / HTML / CSS / JS, TiDB-compatible state and optimistic revisions preserved.
- Optional Groq STT (Whisper Turbo) and optional Groq TTS (Orpheus) adapters use raw HTTPX, bounded requests/responses, durable fail-closed quotas, single bounded retry and rate-limit circuit. No new application dependency. Local browser voice remains default; the deployed user's own device no longer needs a local recognition pack if hosted voice is later approved and available.
- New endpoints: GET /api/v1/voice/capabilities, POST /api/v1/voice/preview, POST /api/v1/guest-interviews/{identifier}/voice/consent, /recording-stop, /transcribe and /speak. Each guest path is owner-bound. Consent is explicit, versioned and revocable.
- Server recording-stop is trusted for transcription deadline, not client timestamp. Same key is idempotent. Per-turn recording allowance, actual duration and client-hint consistency, server elapsed time, provider duration crosscheck, durable quotas, and per-turn optimistic lock are enforced. 15s transcription grace; separate 5s answer grace after server transcript creation. Existing browser-STT timing unchanged. Pending transcript is not an answer until submitted; answer uses server-owned text; previous answers remain on failure.
- Voice-only room: no visible editable answer form. Hidden nonfocusable transcript buffer preserves internal accessibility/JS contract. Browser STT marks source browser_stt; hosted submits pending_transcript_id with server-owned text. Browser source marker is NOT cryptographic microphone attestation.
- MediaRecorder, speech onset, silence handling, turn deadlines, retries, explicit fallback, consent opt-out, local camera, WebAudio WAV playback and audio-driven avatar mouth motion. Selected voice identity follows voice ID. No raw recorded audio stored by InterviewCrest (DB, R2, logs, disk); provider retention/terms must be approved separately. Actual camera expression is not inferred as hiring confidence or emotion.
- Compressed audio metadata is validated fail-closed; it is not complete decoding/attestation. Unknown or unverifiable browser containers are rejected, not guessed. Reserve whole turn budget rather than trusting container metadata for quota.

## Resolution 3: exact route body limit
app/core/http_security.py: full-match canonical compact/dashed UUID route, POST only, media type multipart/form-data only. 4,194,304-byte audio file + 65,536-byte framing = 4,259,840-byte total request. Declared length validation is retained; actual ASGI chunks are counted before append/parsing and overflow aborts immediately. Existing image exceptions and 32,768-byte API mutation body cap remain unchanged. Wrong method on the exact voice route receives the ordinary 32 KiB cap; unrelated GET/HEAD/OPTIONS keep original bypass. Wrong media type receives 415 if within normal cap, 413 if above 32 KiB; prefix lookalikes and wrong UUID/path are not exempt. The transcribe handler re-enforces total, file and independent framing cap, and retains auth/consent/stop/duration/quota checks. Only fixed route template, safe numeric content-length (or None), and voice_body_limit code are logged on the size rejection; no body, audio, transcript, ID, or key.
TDD evidence: original long WAV request and 4 new ASGI conditions failed before fix. After fix, 64-second 16k PCM WAV reaches the real handler and returns mocked transcript. Tests cover missing/lying length, early abort with unread trailing chunk, exact path, GET/PUT, wrong type, unchanged image exceptions, independent 4 MiB file and framing, outsider, revoked consent, missing stop, mismatched duration, quota/retry, and no state write on oversized request.

## Source files (Phase 2)
- app/core/http_security.py
- app/integrations/audio_duration.py
- app/integrations/groq_voice.py
- app/modules/interviews/voice_router.py
- app/modules/interviews/guest_routes.py
- app/staging_runtime.py
- scripts/launch_staging_workspace.py
- app/static/cloud-voice.js, guest-preflight.js, stitch-configure.js, guest.js, voice-playback.js, voice-input.js, call-session.js, interviewer-avatar.js, stitch-live-reference.css
- app/templates/guest-studio.html, guest-setup.html, stitch-legal-content.html, stitch-help-content.html
- tests/test_voice_audio_duration.py, test_phase2_groq_voice.py, test_phase2_voice_routes.py, test_voice_body_limit.py
- scripts/qa_voice_hosted_phase2.py
- docs/PHASE2_STATUS.md

## Verification
- python -m unittest tests.test_voice_body_limit tests.test_phase2_voice_routes tests.test_phase2_groq_voice tests.test_voice_audio_duration tests.test_http_security -q: 33 passed (before three additional route scenarios).
- python -m unittest tests.test_phase2_voice_routes -q: 12 passed after extra recovery/ownership/overhead cases.
- python -m unittest discover -s tests -q: 497 passed in 196.885s, exit 0. Includes Phase 1 legacy tests. Existing dependency deprecation warnings and expected simulated security/provider warnings only.
- Node syntax verification: all eight changed voice JS files passed.
- scripts/qa_avatar_camera.py: actual Edge via Playwright, exit 0, 33 layout checks, studio voice, camera filters, identity, timed mouth poses, listening, closing, score.
- scripts/qa_voice_hosted_phase2.py: enhanced actual Edge test exit 0 (27.73s process runtime): 11 Configure + 11 Live Room layout widths including short landscape; hidden noneditable transcript buffer; browser recognition deliberately unavailable; explicit hosted consent; actual synthetic MediaRecorder WebM, mocked STT/TTS, saved answer; simulated TTS failure, explicit retry, consent withdrawal preserved answer; both STT paths unavailable blocked setup with retry. An earlier enhanced run failed due to Playwright wait_for_function using unsafe-eval disallowed by CSP; corrected the QA assertion to locator-based polling (no production security change). Final status PASS.

## Feature gates and deployment approval
No keys activated. IC_VOICE_ENABLED=false by default; IC_VOICE_REAL_USERS_APPROVED=false and IC_LLM_GROQ_APPROVED_FOR_REAL_USERS=false by default. Hosted Groq is mocked only for tests; IC_VOICE_TTS_PROVIDER defaults browser. Quotas are bounded to defaults, not a guarantee of provider free tier: STT 80/day, 6000 seconds/day, 8 RPM, 2700 owner seconds/day; TTS 80/day, 20/session, 8 RPM, 200 chars/chunk. Provider-specific account quota may be lower. No paid resources created, no real API request, no laptop server restart performed.

## Remaining release gates (not performed)
Owner review and approval before any network provider, privacy and retention review, real quota/model entitlement check, actual staging validation with a deliberately approved account. Physical Android Chrome and iOS Safari: mic permission, camera, speaker/Bluetooth, background/lock/unlock, connection loss, real recorded audio container compatibility, voice latency and clarity, revocation, and actual end-to-end report. Hosted availability and natural TTS are not proven by mocked WAV. Browser testing is representative, not universal hardware compatibility. No Render deployment. No Phase 3 started. Production/main remains untouched.


## Subsequent approved staging-readiness remediation
Phase 1/2 remain accepted and closed. The optional beta gate and separate hosted staging identities are later additive release prerequisites. See docs/RENDER_STAGING_CHECKLIST.md. Secret inputs and beta code are process environment only for runtime; the existing Windows local-only bootstrap injects protected credentials into process env in memory. Real .env variants and client-secret JSON are Git-ignored. .env.staging.example is a safe template with blank secret fields and all real-provider approval flags false. Render requires dedicated staging secret env values; no actual keys/flags were activated, no server restarted, no push or deploy, RELEASE HOLD. Subsequent additive regression: 513 Python tests passed, beta browser form six responsive layouts passed.
