<p align="center">
  <img src="app/static/interviewcrest-owner-logo-hd.svg" width="280" alt="InterviewCrest">
</p>

<h1 align="center">InterviewCrest</h1>

<p align="center">
  Voice-first AI interview practice, designed for real conversations and meaningful improvement.
</p>

<p align="center">
  <a href="https://interviewcrest-staging.onrender.com/">Live staging demo</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

<p align="center">
  <strong>Python 3.14</strong> · <strong>FastAPI</strong> · <strong>SQLAlchemy</strong> · <strong>HTML / CSS / JavaScript</strong>
</p>

> **Project status:** Active development. The `Develop` branch is deployed to a limited Render staging environment. Production release remains on **HOLD** until the remaining acceptance gates are met. Hosted AI and voice depend on the service's approved configuration, account access, consent, quotas and provider availability.

## Overview

InterviewCrest is an interview-preparation platform for students, graduates, career changers and professionals. Instead of treating practice as a static quiz, it provides a structured, spoken conversation with an AI interviewer, followed by evidence-based feedback and a personal improvement plan.

The goal is to help candidates practise explaining their experience, thinking through questions and giving clearer answers before an actual interview. InterviewCrest is a learning and coaching tool, not an automated recruitment or hiring system.

## Table of contents

- [Core features](#core-features)
- [Interview experience](#interview-experience)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Configuration and deployment](#configuration-and-deployment)
- [API overview](#api-overview)
- [Privacy and security](#privacy-and-security)
- [Testing and quality](#testing-and-quality)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Attribution and licensing](#attribution-and-licensing)
- [Support](#support)

## Core features

| Feature | What it provides |
| --- | --- |
| Role-based practice | Discover curated tracks or enter a custom job title, select an experience level and relevant interview focus, and add optional interview context. |
| Natural voice interviews | Spoken interviewer prompts and candidate responses, captions where supported, clear turn states, and speech-aware timing. Eligible prepared prompts are warmed after consent using a bounded, quota-limited cache path. |
| Adaptive conversation | A prepared question plan and deterministic answer-aware probes keep the live conversation moving; optional AI review runs after completion in the fast interview flow. |
| Realistic interviewer avatars | Voice-linked male and female 3D interviewers, audio-driven lip movement, natural expressions and upper-body motion, with a lightweight 2D fallback. |
| Intelligent camera setup | Browser-local face and shoulder positioning guidance, natural lighting, adjustable smoothing and background blur, device selection and adaptive quality. |
| Audio setup | Microphone, speaker and voice checks, optional device-local background-noise analysis, and explicit retry states. |
| Reliable session flow | Answers are saved before subsequent review, with duplicate-submission protection and reconnect recovery. |
| Actionable feedback | Quick Score, Full Report, answer-specific evidence, reference points, improvement suggestions and practice targets. |
| Account and progress | Email verification, sign-in and password recovery, Google sign-in where configured, saved interview history, comparable progress and profile controls. |
| Preparation resources | Research-informed articles, guided tours, role tracks, device troubleshooting and support. |
| Responsive interface | Desktop, tablet and mobile layouts, keyboard access, meaningful feedback states and reduced-motion support. |

## Interview experience

1. **Explore** — choose a role from the homepage, role tracks or a preparation article.
2. **Configure** — enter a job title, select focus and speaking budget, choose an interviewer voice, complete the device checks and review consent choices.
3. **Practise** — answer spoken questions in the Live Room. The selected voice, avatar, camera and filter preferences carry into the session.
4. **Review** — finish the session and inspect the Quick Score. Eligible completed sessions can be saved to a verified account for a detailed Full Report.
5. **Improve** — revisit answer-level feedback, use suggested practice targets and track comparable completed interviews over time.

The 1-, 5- and 15-minute modes refer to **answer-time budgets**, not a guarantee of total call duration.

| Mode | Planned questions | Suitable for |
| --- | ---: | --- |
| 1-minute Quick Practice | 3 | Getting started and short rehearsal |
| 5-minute Adaptive Practice | 6 | Focused rehearsal with follow-ups |
| 15-minute Full Interview | 14 | A longer mixed conversation and structured review |

The hosted access policy permits one guest trial when configured, then requires sign-in. Optional hosted text and voice features additionally require verified access and the respective consent. A reference plan remains available when supported; fallback or service-unavailable states are identified rather than presented as successful cloud generation.

### How the AI works

- **Plan preparation:** the backend prepares questions using the selected role, focus, context and duration; curated reference plans do not need a hosted model.
- **Conversation:** the fast interview flow selects prepared answer-aware probes and commits each next-question lock with the saved answer. Optional AI review is deferred until completion. Earlier API sessions retain their bounded adaptive review contract.
- **Report completion:** Quick Score and Full Report show persisted per-answer review counts, including pending, completed, unavailable and answers without extra review. Saved reference evidence remains readable during processing; an unavailable review is never a score.
- **Evaluation:** the server computes reference coverage from saved answers and versioned rubric evidence. Custom roles without a calibrated reference rubric do not receive invented competency scores.
- **Coaching:** validated, answer-grounded guidance helps candidates structure and improve future responses. It is separate from the reference score.

The model does not decide hiring suitability, personality, emotion or honesty. A reference-coverage score is neither a hiring prediction nor proof of semantic correctness.

## Architecture

InterviewCrest uses a modular monolith: FastAPI renders the web interface and owns authentication, interview state, persistence, validation and provider boundaries. Browser-side JavaScript handles interactive device checks, playback, media previews and responsive state.

```mermaid
flowchart TD
    A["Candidate browser"] <-->|HTTPS + session cookies| B["FastAPI web and API layer"]
    A --> C["Local camera and audio setup"]
    C --> D["MediaPipe + 3D renderer"]
    B --> E["Auth and account modules"]
    B --> F["Interview state and planning"]
    F --> G["Reference evaluation and coaching"]
    B --> H["SQLAlchemy persistence"]
    H --> I["SQLite — disposable local preview"]
    H --> J["TiDB — hosted staging"]
    B --> K["Consent, quotas and provider adapters"]
    K --> L["Groq LLM and voice — optional"]
    K --> M["Google OAuth and Brevo email"]
    K --> N["Private Cloudflare R2 media"]
```

Camera frames and temporary landmark/mask data stay in the browser. HeadAudio uses interviewer playback for lip synchronization, not the candidate microphone. Optional background-noise analysis runs locally only when requested. Hosted speech recognition is a separate consent-controlled path.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Persistence | SQLAlchemy, Alembic, SQLite for disposable development, TiDB/MySQL-compatible hosted database |
| Frontend | Server-rendered HTML templates, CSS, vanilla JavaScript, local fonts and icons |
| AI and voice | Local/reference practice, optional Ollama, Groq adapter via HTTPX, hosted STT/TTS when approved |
| Avatar and vision | Three.js, Rocketbox models, HeadAudio, Google MediaPipe Face/Pose Landmarker, Image Segmenter and Audio Classifier |
| Authentication | Signed sessions, email OTP, Google OAuth where configured |
| Email and storage | Brevo transactional email, private Cloudflare R2 object storage |
| Hosting | Render Web Service |
| Verification | Python unittest, Node.js test runner, browser QA with Playwright |

## Repository structure

```text
InterviewCrest/
├── app/
│   ├── api/             # Versioned API routing
│   ├── core/            # Configuration, security, quotas
│   ├── db/              # Persistence and models
│   ├── integrations/    # AI, voice, email, OAuth and media adapters
│   ├── modules/         # Auth, interviews, evaluation, users, learning, support
│   ├── static/          # Browser scripts, styles, fonts and pinned models
│   ├── templates/       # Server-rendered application pages
│   └── staging_runtime.py
├── migrations/          # Alembic schema history
├── scripts/             # Local launchers, QA and release checks
├── tests/               # Python regression and integration tests
├── docs/                # Architecture, API, design and release documentation
├── requirements.txt
├── constraints-local.txt
├── .env.staging.example # Safe, unfilled configuration template
├── CONTRIBUTING.md
└── README.md
```

For deeper context, read the [repository map](docs/REPOSITORY_STRUCTURE.md), [page map](docs/INTERVIEWCREST_PAGE_MAP.md), [architecture notes](docs/ARCHITECTURE.md) and [API documentation](docs/API.md). Some dated documents describe earlier implementation stages; current source and owner-reviewed release checks take precedence.

## Getting started

### Prerequisites

- Python 3.14 and Git.
- Node.js for JavaScript tests.
- A supported browser for local camera, microphone and speaker testing.
- Optional Playwright and Microsoft Edge for browser QA.

The default development path does **not** require a real cloud account, provider keys or access to the hosted database.

### 1. Clone and install

Open PowerShell in a directory where you keep your projects:

```powershell
git clone --branch Develop https://github.com/programmingpioneer/InterviewCrest.git
cd InterviewCrest
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints-local.txt
.\.venv\Scripts\python.exe -m pip check
```

Use the documented Python version. If you already have a working project environment, reuse it rather than reinstalling everything.

### 2. Start the disposable preview

Use a fresh development PowerShell session without hosted provider credentials or approval flags:

```powershell
$env:IC_ENV = 'development'
.\.venv\Scripts\python.exe -m scripts.launch_guest_preview
```

Open **http://localhost:8777/**. The preview binds to loopback, creates a disposable SQLite database and simulates email. Use synthetic `@example.com` accounts, never actual personal credentials. Press Ctrl+C to stop the preview. If the port is already in use, check which process owns it instead of starting a second copy.

An optional preinstalled Ollama model can be selected with `IC_GUEST_OLLAMA_MODEL` and `IC_GUEST_OLLAMA_TIMEOUT`. Without it, supported reference practice remains usable. Browser voice support and permission behavior vary by operating system and browser.

> The separate owner-only local staging workspace uses port 8778 and approved dedicated services. It is not necessary for normal contributions.

## Configuration and deployment

Use [.env.staging.example](.env.staging.example) as the canonical list of supported hosted configuration names. Sensitive values stay blank in the repository. Render Secret Environment variables and Secret Files, or protected local credential loading for authorized Windows staging, supply real credentials outside source control.

| Configuration group | Examples |
| --- | --- |
| Runtime and database | `IC_ENV`, `IC_BASE_URL`, `IC_SECRET_KEY`, `IC_DATABASE_URL`, `IC_DATABASE_CA_FILE` |
| Media | `IC_R2_ENDPOINT`, `IC_R2_BUCKET`, `IC_R2_ACCESS_KEY_ID`, `IC_R2_SECRET_ACCESS_KEY` |
| Account services | `IC_BREVO_API_KEY`, `IC_EMAIL_FROM`, `IC_GOOGLE_CLIENT_ID`, `IC_GOOGLE_CLIENT_SECRET` |
| Cloud text | `IC_LLM_PROVIDER`, `IC_LLM_MODEL`, `IC_LLM_API_KEY`, `IC_LLM_GROQ_APPROVED_FOR_REAL_USERS` |
| Cloud voice | `IC_VOICE_ENABLED`, `IC_VOICE_REAL_USERS_APPROVED`, `IC_VOICE_API_KEY`, provider/model and quota settings |
| Access and timing | `IC_CLOUD_ACCESS_MODE`, `IC_GUEST_TRIAL_LIMIT`, `IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS` |

- Local development uses disposable data. Hosted staging uses dedicated TiDB and private R2 resources; it does not persist the application database on local disk.
- The hosted factory validates required infrastructure and fails closed when critical configuration is missing.
- Staging and production use the same application code with separate configuration and credentials. No production activation or migration is implied by a staging deployment.
- Manual deployments follow the owner-approved [Render staging checklist](docs/RENDER_STAGING_CHECKLIST.md) and [deployment runbook](docs/OWNER_DEPLOY_RUNBOOK.md). The hosted entry point is `app.staging_runtime:create_app`, with `/readyz` as the readiness endpoint.
- AI and voice approvals are off in the example configuration. Do not change live provider gates, infrastructure or database schema without owner authorization.

## API overview

The web application uses versioned API contracts alongside server-rendered pages. This is a selected map, not a complete API specification. Session-bound operations enforce authorization and applicable consent and quota requirements.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health` | Application health |
| GET | `/readyz` | Hosted readiness and critical dependency check |
| POST | `/api/v1/guest-interviews/focus-options` | Resolve interview focus options |
| POST | `/api/v1/guest-interviews` | Create a practice session |
| GET | `/api/v1/guest-interviews/{identifier}` | Read current session state and question plan status |
| POST | `/api/v1/guest-interviews/{identifier}/answer` | Submit a candidate answer |
| POST | `/api/v1/guest-interviews/{identifier}/skip` | Advance past a question |
| POST | `/api/v1/guest-interviews/{identifier}/finish` | Finish and prepare the result |
| POST | `/api/v1/guest-interviews/{identifier}/claim` | Claim an eligible guest session with an account |
| GET | `/api/v1/voice/capabilities` | Caller-specific voice readiness |
| POST | `/api/v1/guest-interviews/{identifier}/voice/transcribe` | Authorized hosted transcription |
| POST | `/api/v1/guest-interviews/{identifier}/voice/speak` | Authorized interviewer synthesis |

For details, inspect the [guest routes](app/modules/interviews/guest_routes.py), [voice routes](app/modules/interviews/voice_router.py) and [API notes](docs/API.md). Do not treat public endpoint names as permission to call a live service repeatedly.

## Privacy and security

- Device permissions are explicit. Camera preview, cosmetic effects, face/pose guidance and the optional ambient-noise check are processed locally, not used to assess candidate competence.
- Hosted text review and speech require their own consent and permitted access. Raw candidate audio is not retained by InterviewCrest; saved transcripts and reports are protected by ownership checks.
- Provider requests and structured output are validated, quota-limited and bounded. Invalid or unavailable AI output cannot be saved as a valid question plan or invented score.
- Authentication uses protected sessions, single-use verification challenges, rate limits and safe recovery flows. HTTP security controls include HTTPS/HSTS on staging, trusted hosts, content security policy and bounded request bodies.
- Profile visibility is controlled by the user. Private report details, answers and account data are not automatically published.
- No secrets, real transcripts, recordings, database files or private screenshots belong in Git. Report potential vulnerabilities privately.

Read the [security notes](docs/SECURITY.md), [threat model](docs/THREAT_MODEL.md) and [current privacy policy](https://interviewcrest-staging.onrender.com/privacy). The documented Groq Inference ZDR setting does not mean usage metadata is never retained.

## Testing and quality

Run tests from the repository root in the isolated development environment:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
$jsTests = Get-ChildItem scripts -File | Where-Object { $_.Name -match '^test_.*\.(cjs|mjs)$' } | Select-Object -ExpandProperty FullName
node --test @jsTests
git diff --check
```

Verification includes route and ownership contracts, reference scoring, OTP/session security, quotas, voice failures, recovery, camera/animation logic, pinned asset integrity and responsive browser workflows. Browser QA should use synthetic accounts and media; real Android/iOS device compatibility must be tested separately.

**Last verified release baseline (30 December 2026):** Develop commit `e1083f3` passed 620 Python regression tests, 35 focused avatar/camera JavaScript tests, automated Configure/Live Room browser checks and the pre-push checker. Forty-two pinned asset hashes matched; staging readiness and nine newly deployed asset endpoints were confirmed. These are recorded results for that revision, not a permanent guarantee of future builds. A broader Node sweep on the same baseline returned 44/46: two legacy camera/voice fixtures lack browser APIs in their mock environment. Those two fixture issues were corrected during the local Fast Interview V2 work; the new local suite passed 51 JavaScript tests. The deployed revision remains the historical baseline until explicitly released.

Before an authorized release, follow the exact manifest and checker process in [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

- Complete physical Android Chrome and iOS Safari interview acceptance, including interruption and network-loss recovery.
- Validate full real-user registration, email/OTP, Google sign-in and hosted conversation/report flows.
- Refine interview question variety, dialogue timing and calibrated feedback using consented evidence.
- Measure avatar/camera performance on lower-powered devices and improve the existing fallback experience.
- Complete production privacy, monitoring, security and rollback acceptance before main is released.

## Contributing

Contributions to product quality, accessibility, backend correctness, test coverage and documentation are welcome through the owner-approved development workflow.

- Start from `Develop`, make a focused feature or bugfix branch, and keep changes limited to the agreed scope.
- Preserve the approved interface, existing stack and secure backend contracts.
- Include reproducible steps, relevant tests and actual verification evidence.
- Never merge to `main`, deploy or alter cloud configuration without explicit approval.

See the complete [contribution guide](CONTRIBUTING.md) and [engineering rules](AGENTS.md). The GitHub [contributors page](https://github.com/programmingpioneer/InterviewCrest/graphs/contributors) records repository contributions.

## Attribution and licensing

InterviewCrest uses third-party libraries, fonts, icons and model assets under their respective licenses. In particular, the 3D interviewer implementation uses Rocketbox, Three.js and HeadAudio; local vision/audio packages use MediaPipe. The fitted female scarf is adapted from *Full Clothes Hijab Ensemble* by SN E KY under CC BY 4.0.

See the checked-in [avatar provenance](app/static/avatar3d-v1/PROVENANCE.txt), [vision provenance](app/static/mediapipe-0.10.32/PROVENANCE.txt) and [audio provenance](app/static/mediapipe-audio-0.10.32/PROVENANCE.txt), with the accompanying license files. Preserve these notices and verify redistribution rights before adding assets.

The repository does not currently declare a root project-wide software license. Public source availability does not grant an unrestricted license to reuse or redistribute InterviewCrest itself.

## Support

- [Help Center](https://interviewcrest-staging.onrender.com/help)
- [Device Setup and Troubleshooting](https://interviewcrest-staging.onrender.com/interview/devices)
- [Contact Support](https://interviewcrest-staging.onrender.com/contact)
- Email: [interviewcrest-support@programmingpioneer.com](mailto:interviewcrest-support@programmingpioneer.com)

For a bug, share the affected page, browser/device, expected behavior, observed result and safe reproduction steps. Never include passwords, API keys or private interview content.

<p align="center">
  Built by <a href="https://github.com/programmingpioneer">Programming Pioneer</a> · Designed to make interview practice more useful, accessible and human.
</p>
