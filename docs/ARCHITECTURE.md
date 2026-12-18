# Architecture
Status: proposed
FastAPI modular monolith; SQLAlchemy and Alembic; compiled Tailwind and modular JS; TiDB with TLS; private R2; Brevo; Cloudflare Workers AI initially. Render hosting proposed.
Modules: core, auth, users, interviews, evaluation, learning, admin, integrations.
Persist session state and turns before external calls. Use transactional quota reservation, ownership checks, idempotency and bounded retries. No production SQLite fallback. Local test SQLite only; TiDB integration tests required.

## AI provider boundary
P06-A7 introduces an offline-tested provider-neutral gateway. See AI_PROVIDER.md for contracts, limitations and activation gates. Existing scripted routes remain unchanged; no external provider active.

## Approved extension boundary (2026-12-18)
See IC-INTERVIEW-LEARNING-LIVE-2026-01.md. Current candidate runtime uses plain CSS and modular JS, not compiled Tailwind. Extend existing modular monolith with reviewed topic knowledge, grounded text engine, real-time adapter and progress services incrementally. MySQL local target is unverified; disposable SQLite preview/tests only, TiDB TLS future. Preserve existing versioned session and evaluation behavior; provider selection and cloud activation require separate approval.
