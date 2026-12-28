# InterviewCrest

Guest-first voice interview preparation. Current source is FastAPI, SQLAlchemy, locally hosted HTML/CSS/JS and optional local Ollama coaching. **Release HOLD.** The product uses the Editorial Cobalt/Teal design. Dashboard is retired; interview history and profile are authenticated. See the canonical page map for active destinations.

## Start the local preview (Windows)

Use Python 3.14 in the project virtual environment. If setting up a fresh local copy, install requirements and run the regression suite. Existing working virtual environments need not be reinstalled.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-local.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Start current guest-first preview from the checkout. If port 8777 already serves the project, do not start a competing process.

```powershell
$env:IC_ENV = 'development'
.\.venv\Scripts\python.exe -m scripts.launch_guest_preview
```

Open http://localhost:8777/. The preview is loopback-only with disposable SQLite and simulated email; use synthetic @example.com accounts. A fresh launch creates a new disposable DB; reuse an existing authorized temporary ic-guest-* guest.sqlite with --reuse-disposable-db <path> only after backing it up. Never enter actual personal credentials into the preview.

Optional local model (only when already installed; no cloud fallback):

```powershell
$env:IC_GUEST_OLLAMA_MODEL = 'qwen2.5:1.5b'
$env:IC_GUEST_OLLAMA_TIMEOUT = '18'
.\.venv\Scripts\python.exe -m scripts.launch_guest_preview
```

Without Ollama, reference questions, scores and curated guidance remain usable. Voice requires a supported browser's local English speech recognition and synthesis; actual device permissions and local language packs are user-dependent. Setup offers one-minute Quick Practice (3 questions), five-minute adaptive Quick Practice (3 main questions and 3 immediate answer-based follow-ups, 50 seconds each) and a 15-minute Full Interview answer allowance. Full plans use seven main questions, five answer-aware probes, two unscored closing reflections. Scores are versioned reference-point coverage, not a hiring or semantic-accuracy prediction.

## Repository and contribution

- [Repository structure and push preparation](docs/REPOSITORY_STRUCTURE.md)
- [Contributor workflow](CONTRIBUTING.md)
- `python scripts/check_repo_candidate.py` inventories the local push candidate without staging or publishing files.

## Current handoff

- [Canonical page map](docs/INTERVIEWCREST_PAGE_MAP.md)
- [Final local QA and checkpoint](docs/FINAL_LOCAL_QA_2026-12-25.md)
- [Production-readiness local pass](docs/PRODUCTION_READINESS_2026-12-25.md)
- [Security threat model](docs/THREAT_MODEL.md)
- [Natural-answer quality](docs/NATURAL_INTERVIEW_QUALITY_2026-12-25.md)
- [Article practice](docs/ARTICLE_PRACTICE_2026-12-25.md)
- [Reference scoring](docs/FULL_REFERENCE_SCORING_2026-12-25.md)

legacy_reference and older 8774/8775 launchers are historical only; don't run or deploy the original application. Keep existing user data and source changes. Production runtime, TiDB/Brevo integration, distributed quotas, independent full security audit and hardware validation remain gated. No push/deployment/migrations/cloud resource creation without owner approval.
