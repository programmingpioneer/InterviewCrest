# Contributing to InterviewCrest

Read [AGENTS.md](AGENTS.md), [repository structure](docs/REPOSITORY_STRUCTURE.md), and the [canonical page map](docs/INTERVIEWCREST_PAGE_MAP.md). Release HOLD applies to every branch.

- Work from the owner-approved baseline only. Create a focused feature or fix branch, preserve existing source changes, and keep main unchanged until owner review.
- Use the existing FastAPI/HTML/CSS/JS architecture. New features need focused tests, real route/interaction validation, accessible responsive UI, and accurate evidence. Do not copy raw Stitch exports into public runtime routes.
- Keep secrets, .env files, local databases, user transcripts/media, original design exports and generated QA screenshots out of commits. Use synthetic fixtures.
- Run the regression suite and JavaScript tests from the repo root. Use the local preview and test data; never touch port 8774 or any production resource.
- Before opening an approved PR, inspect the exact diff and candidate manifest. Describe changes, executed tests, remaining gaps, and screenshots only if they contain synthetic data. The owner reviews and approves any push, PR merge or deployment.

See [README](README.md) for the local startup and dependency instructions. Production security and external integrations remain gated.
