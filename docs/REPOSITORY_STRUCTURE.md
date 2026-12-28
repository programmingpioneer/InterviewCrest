# Repository structure and push preparation

**Release HOLD.** The current local product is a guest-first FastAPI modular monolith. This is the repository map, not authorization to publish or deploy it.

| Folder | What belongs here |
|---|---|
| `app/core/` | Runtime config, HTTP security, rate limits, AI usage boundaries |
| `app/db/`, `migrations/` | SQLAlchemy models, database setup and Alembic history |
| `app/modules/auth/`, `users/` | Sessions, account verification/recovery and ownership |
| `app/modules/interviews/` | Guest interview state, adaptive plans, history and reports |
| `app/modules/evaluation/` | Versioned reference scoring, coaching and evidence |
| `app/modules/learning/`, `support/` | Learning/reference content and support requests |
| `app/integrations/` | Local AI provider and mail boundaries |
| `app/templates/`, `app/static/` | Server-rendered HTML, shared styles, JS, fonts and images |
| `scripts/`, `tests/` | Local preview, repeatable verification and optional source generators |
| `docs/` | [Canonical page map](INTERVIEWCREST_PAGE_MAP.md), [security](SECURITY.md), [architecture](ARCHITECTURE.md) and historical evidence |
| `design/` | Original owner-provided visual references, kept locally; two curated scoring-generator inputs are publishable candidates |
| `legacy_reference/` | Ignored, preserved original/retired files and private local cleanup backups |

## Active entry point

Run `python -m scripts.launch_guest_preview` in the project virtual environment. The active server is loopback port 8777; do not replace existing user data or touch 8774. No credentials, actual interview data, media, SQLite files or user screenshots belong in Git. Old preview and Admin Studio assets are intentionally retained for local reference and compatibility; they are not a production Admin Studio or a deployment recommendation.

## Dependencies

`requirements.txt` is the declared dependency list. `constraints-local.txt` records the installed, tested Windows/Python 3.14 versions without forcing unrelated installations. Use it when reproducing this local baseline, subject to platform compatibility. Browser QA also requires Playwright, Edge and Pillow. Optional Stitch import/generation scripts may use local original design exports, BeautifulSoup and icon tooling; that is not needed to run the generated application.

## Before an authorized push

1. Run `python scripts/check_repo_candidate.py` for candidate counts and hygiene findings; add `--snapshot` to create a clean disposable copy without Git history or private files.
2. Test the clean candidate: Python regression suite, Node fixtures, and safe disposable preview. Never use production data or credentials.
3. Review the explicit changed paths, including deliberate tracked deletions, in a dedicated local branch/PR. Do not use a blanket push or merge to main.
4. Check actual remote visibility, branch protection, ownership, production credentials, distributed limits and TiDB/email staging separately. A clean local checkout is not a production certification.

The source exports remain on the owner computer. Thirty-eight retired or identical files (11 templates and 27 static assets) were removed from the active checkout; verified rollback copies remain in the ignored cleanup archive; the active font CSS uses the existing identical local font assets. No dependency installation, commit, push or production action performed by this cleanup.

## Local verification, 27 December 2026
- Candidate without ignored raw exports, obsolete files, media or local databases: 657 files, approximately 6.4 MiB. Two curated generator inputs retained; original design exports and licenses preserved.
- A separate clean copy compiled and passed all 292 Python regression tests and all eight Node fixture files after the 34 additional retirements. The pruned copy started an isolated preview and passed 108 responsive motion/selection browser states without page errors. Existing local dependencies were reused; a fresh network dependency installation and production platform test remain pending.
- Git diff whitespace check and candidate token/path pattern scan passed. Correct existing origin verified, no staged files, main commit unchanged. No push/deployment.
