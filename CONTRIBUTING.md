# Contributing to InterviewCrest

Thank you for helping improve InterviewCrest. Contributions should make interview practice more useful, reliable, accessible or secure while preserving the approved product experience.

## Before you begin

Read the [README](README.md), [engineering rules](AGENTS.md), [page map](docs/INTERVIEWCREST_PAGE_MAP.md) and the relevant implementation files. Dated design and handoff documents are useful context, but the current source and the latest owner-approved requirements govern changes.

Good starting points include reproducible bugs, mobile layout issues, accessibility, interview-flow reliability, test coverage and documentation. Discuss significant architectural changes, new dependencies, model/provider changes, schema changes or new features with the owner before implementing them.

## Development workflow

1. Confirm the intended scope and start from the approved `Develop` baseline.
2. Create a focused branch. Keep existing uncommitted changes and never reset or overwrite another contributor's work.
3. Reproduce the problem or define the acceptance criteria before changing code.
4. Make the smallest complete implementation, including relevant tests.
5. Run the verification checks, inspect the actual diff and prepare evidence for review.
6. Submit your branch or pull request only after owner approval. Merge and deployment are separate decisions.

For a **fresh, clean clone**, the branch setup is:

```powershell
git switch Develop
git pull --ff-only origin Develop
git switch -c fix/descriptive-issue-name
```

Use a `feat/`, `fix/`, `docs/` or `test/` branch name that describes the work. Avoid force pushes and history rewrites. Do not push directly to `main`.

## Local development

Follow the [getting-started instructions](README.md#getting-started). Prefer the disposable SQLite preview at port 8777 with synthetic data and simulated delivery. The separate 8778 Windows staging workspace is reserved for owner-approved integration checks. Never start or stop the historical port 8774, replace a user's database, or use production data for routine work.

Do not add a parallel application, replace the FastAPI/HTML/CSS/JavaScript architecture or add unrelated dependencies. Keep environment-specific configuration outside the source.

## Engineering standards

- **Backend:** validate untrusted input, enforce authorization at the server, protect ownership, preserve response contracts and keep database writes atomic and idempotent where required.
- **AI:** treat user context as untrusted data. Validate structured model output, preserve strict quotas and safe fallbacks, never log prompts or fabricate scores or evidence.
- **UI:** preserve approved references, local assets and shared design tokens. Use meaningful loading, success, error, empty and retry states. Respect reduced motion and keyboard interaction.
- **Media:** request device permissions only when needed. Keep camera effects and guidance local; do not introduce hidden recording or unconsented uploads. Preserve the microphone, camera and avatar lifecycle.
- **Accessibility and performance:** check mobile, tablet and desktop layouts, small screen heights, zoom, focus, contrast, overflow and touch controls. Lazy-load heavyweight models and verify their fallback.
- **Testing:** add or update tests at the user-facing contract when behavior changes. Use synthetic fixtures and mock cloud providers. Report actual results rather than assumptions.

## Verification

From the repository root, activate the project environment or use the explicit Python path:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
$jsTests = Get-ChildItem scripts -File | Where-Object { $_.Name -match '^test_.*\.(cjs|mjs)$' } | Select-Object -ExpandProperty FullName
node --test @jsTests
git diff --check
```

For visual changes, run the relevant browser QA with disposable data and inspect actual screenshots. Cover small phones, tablets, desktop, short landscape and representative 200% zoom. Record which browsers, viewports and states were tested. Clearly distinguish an automated fake-media test from a physical-device test or a live provider call.

The [QA scripts](scripts/) include focused interview, camera, avatar, hosted-voice and public-page checks; inspect the script's fixture and arguments before invoking it. Do not use actual account details in recordings or screenshots.

## Commit and review

Use a descriptive Conventional Commit subject, such as:

```text
fix(auth): keep verification page visible after resending code
feat(interview): preserve camera selection in live room
docs(readme): document hosted staging architecture
test(voice): cover permission-denied retry
```

A pull request or handoff should include:

- What changed and why, with the related issue or owner instruction.
- A summary of user-visible behavior and affected routes, files or API contracts.
- Exact tests run, outcomes and any unverified scenarios.
- Synthetic screenshots or recordings for visual work, where appropriate.
- Security, privacy, data/schema, configuration and performance implications.
- Rollback or recovery concerns, if any.

Keep unrelated refactors and generated files out of the diff. Inspect the existing [repository structure](docs/REPOSITORY_STRUCTURE.md) for file placement.

### Owner-only release checks

Release HOLD remains in effect. Only the owner or an explicitly authorized operator may publish a reviewed release on `Develop`; production and `main` require separate approval.

For the approved release, review literal changed paths, create the exact staged manifest as BOM-free UTF-8 outside the repository, and stage only those paths. Run:

```powershell
git diff --cached --check
.\.venv\Scripts\python.exe scripts\check_pre_push.py --intent-file "<reviewed-manifest-path>"
```

The checker expects `Develop`, the exact reviewed staged set or a clean tree, safe example configuration, no credential or artifact flags and a full passing regression. Audit-only mode is not a substitute for a PASS. Before any approved push, fetch and verify the remote ancestry, clean tree and intended branch. Never use a blanket `git add .` or force push. Follow the [staging checklist](docs/RENDER_STAGING_CHECKLIST.md) and [owner deployment runbook](docs/OWNER_DEPLOY_RUNBOOK.md) for rollout and verification.

## Dependencies, assets and secrets

- Never commit a filled `.env`, tokens, passwords, OAuth secret JSON, signing keys, private customer records, local databases, logs, captures or raw audio/video.
- Do not put secrets in chat, issue comments, documentation, commit messages, code examples or screenshots.
- Use pinned and licensed assets. Retain attribution, license notices and integrity manifests, including for MediaPipe and avatar models. Verify hashes before changing byte-pinned assets.
- Changes to risk limits or secret checks require explicit owner review; never weaken security rules to make a test pass.

## Reporting bugs and security issues

Use the [project support page](https://interviewcrest-staging.onrender.com/contact) for user-facing problems. Describe steps to reproduce, the expected outcome, the actual outcome and your browser/device. Share only synthetic or sanitized evidence.

Report a possible security or privacy vulnerability privately to [interviewcrest-support@programmingpioneer.com](mailto:interviewcrest-support@programmingpioneer.com). Do not post exploit payloads, real account data or credentials publicly.

Treat other contributors respectfully. Focus feedback on the work, avoid personal attacks and protect candidate privacy. The owner will review scope, compatibility, evidence and release readiness before integration.

See the [README](README.md) for project overview, community links and third-party attribution.
