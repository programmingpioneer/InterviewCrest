# Guest practice local implementation

Release HOLD. The connected app uses a guest-first landing, short articles, guest setup, voice-first studio, quick score and a free account report. The Learning Hub entry points redirect to Articles. Historical interview records and reports keep their original ownership and routes. There is no paid tier.

## Disposable preview

From the project directory, run:

```powershell
.\.venv\Scripts\python.exe -m scripts.launch_guest_preview
```

Open http://localhost:8777/. The runner initializes a separate temporary SQLite database and seeds supported roles. Use an @example.com test email when trying registration in this loopback-only preview. Its verification screen fills the disposable test code. The existing local mail adapter remains simulated. Port 8774 and existing databases are outside this runner.

## Live local model

Set IC_GUEST_OLLAMA_MODEL to an installed local model tag before starting the preview. The adapter uses a fixed loopback Ollama endpoint at 127.0.0.1:11434. Setup offers an explicit opt-in when the model is configured. The starter question is from the reference bank. Following an answer, parallel interviewer, accuracy and clarity tasks receive the role, question and submitted text. They use structured outputs. Accuracy criteria are versioned by the saved session, and supporting quotes must occur in the actual answer. Browser-observed dictation duration and lighting are displayed separately from the score. Audio and camera frames are not sent.

For CPU or cold-start runs, set IC_GUEST_OLLAMA_TIMEOUT to the number of seconds allowed for local requests. The default is 9 and the maximum is 60. Requests that exceed it leave the saved answer intact and use the available reference practice.

Saved turns always precede inference. A timeout or invalid output leaves reference questions available and the saved answer intact. Generated questions without validated review remain unscored. Reference scores indicate detected coverage. They cannot prove factual correctness. Data Analyst is one supported pilot role. English speech requires a browser with local speech support and a downloaded language pack.

## Storage and authorization

A private guest cookie authorizes unclaimed room and score access for 24 hours. Starting practice cleans expired, unclaimed rows. Claim requires the original guest cookie and an authenticated account. The transaction copies the submitted transcript to one normal account history entry and marks that guest report as account-owned. A session identifier alone grants no access. Claimed reports remain accessible only by that account. Early completion can produce an unscored report. The score and report pages distinguish unreviewed answers.

Migration 0011 adds guest_interviews. The repo's Alembic environment remains restricted to disposable test databases. A production migration, mail integration, real model validation, device tests, retention scheduling and quotas beyond the single-process local rate limit are separate release gates.


## 22 December continuation

Configure: role quick picks, five seniority choices, English only, focus, selected session summary, and local mic/camera/speaker preflight. Fixed external submit button and restarted only port 8777 with a verified SQLite backup of the previous disposable preview. Studio: improved responsive navy layout and speech-linked voice indicator. Guest history is account-only at /guest/history; previous role/topic history links remain available. Mobile browser guest signup, verification, login, full report and same-report history reopen passed. Camera and microphone fake-device checks passed, speaker test started (physical audio not verified). Fifty public/setup/history viewport checks and eighteen setup/room width checks passed. Ollama download remains separate, no live model claim until actual inference succeeds. Release HOLD.
