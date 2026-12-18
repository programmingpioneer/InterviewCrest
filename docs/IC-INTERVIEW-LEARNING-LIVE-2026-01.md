# IC-INTERVIEW-LEARNING-LIVE-2026-01
Owner-approved direction (2026-12-18). Planning baseline, not implementation completion.
Release: HOLD. Preserve the existing local work through IC-P06-A10.8 and the original Downloads reference.

## Product vision
InterviewCrest ? Learn / Practice / Perform.
A preparation and practice platform for university students, graduates, job seekers and experienced professionals.
Three connected but dedicated experiences:
1. Interview Learning Hub: reviewed category/topic questions, answers, explanations, examples and guidance.
2. AI Text Interview: role/topic/level-specific saved conversation with learning and realistic modes.
3. Live AI Interview: genuinely two-way real-time speech, interruptions, captions, context-aware follow-ups and optional local camera. Current turn-based studio is a fallback, not this completed feature.

## Learning Hub
Expandable categories: University & Admission (admission, scholarships, viva, internships); HR & General; Software Engineering; Web Development; Data Science & AI; Cybersecurity; Business & Management; Behavioral Interviews; Government & Banking; International Careers.
Directory -> category/role overview -> topic -> nested subtopic -> dedicated lesson.
Software Engineering example: fundamentals, programming languages, OOP (classes and objects, encapsulation, inheritance, polymorphism, abstraction), data structures, databases, software engineering, system design. Desktop LEFT expandable topic navigation, mobile accessible collapsible drawer. Main content has introduction, detailed explanation, interview questions, professional sample answers, practical examples, follow-up questions, common mistakes, sources, text/live practice actions and my progress.
Example encapsulation vs abstraction question and BankAccount/ATM example are illustrative until source review; not a verified employer question. All categories, topics and question content expandable by authorized staff.

## Content accuracy and provenance
Classify sources: official technical documentation; official admission/scholarship guidance; public employer guidance/requirements; reported candidate experience (explicitly anecdotal); established behavioral frameworks; reviewed original or AI-assisted practice scenarios. Do not present invented questions as real interview experiences or imply employer endorsement.
Record source links, source category, attribution/license or permitted use, difficulty, explanation, publication/review state, last-reviewed date and revision provenance. Write original explanations; avoid copying proprietary question banks or leaking private interview materials. Distinguish verified concepts from reported occurrence, and label sample answers as examples rather than guaranteed correct hiring responses. Use source review, technical validation and expert review before publication. Workflow Draft -> Review -> Approved -> Published -> Revision. A published revision remains stable while a new draft is reviewed. Support correction/withdrawal and auditable review.

## Text Interview
Dedicated chat workspace with selected category, role, topic/subtopic, difficulty and language, history, saved transcript, adaptive follow-ups and answer review.
Learning mode gives explanation and improvement after each answer. Realistic mode withholds coaching until the interview ends. Both use server-authorized session context and reviewed content. Topic-specific practice links from lessons.
Continue in live interview with same topic and saved context; explicit consent before transfer, preserve transcript and ordering, avoid duplicate submission/usage charges, make transition semantics and fallback explicit. Do not claim text/live continuity until verified.

## Live AI Interview
Separate studio with natural two-way speech, context awareness, interruptible playback, adaptive difficulty, captions, mute, optional local camera, pause/end, reconnect and text fallback. Reuse current studio/device controls where compatible. Preserve saved turns before evaluation; support uncertain outcomes safely. Live provider is not selected or connected. Camera is optional and local; no facial, personality, confidence, nervousness or emotion scoring. Observable speech metrics are advisory and must not become hiring scores. No raw media retention by default. Clear disclosure and consent before external audio/transcript transmission, documented retention/deletion, bounded session/cost limits and credential isolation.

## User journey and progress
Select category -> role/topic -> learn -> practice text -> optionally continue/start live -> evaluate -> improvement plan -> recommended lessons -> repeat. Track actual learning completions, saved questions, interviews and progress separately; no fabricated metrics. Version rubrics and explain scope. Technical feedback requires evidence-backed reviewed material and tested rubrics; existing general-practice-v1 cannot assess technical knowledge. Synthetic report labels remain. No claim of guaranteed interview success.

## Admin Studio
Category Manager, nested Topic Manager, Question Bank, Source Manager, Markdown/code Content Editor (sanitized output), Review Queue, AI Configuration (no exposed secrets), Interview Analytics, Cost Management, Audit History. Enforce separate staff permissions and server-side authorization; record review/publish/withdraw actions and revisions. Existing admin access endpoint and static UI are not a working content management system.

## Candidate navigation and UX
Dashboard, Learning Hub, Text Interview, Live Interview, My Interviews, My Progress, Saved Questions, Settings. Separate destinations share common category/topic/session context and permissions. Preserve current routes and existing Preparation Library during incremental migration. Royal blue/slate candidate and public surfaces; navy/teal admin. Responsive at 320,360,390,430,768,1024,1366,1440,1920 CSS px; desktop left topic sidebar, mobile drawer, keyboard and touch accessibility, reduced motion, clear loading/empty/error states, no gratuitous gradients or animations. Do not replace already tested local studio with a decorative mock.

## Architecture and protection
Keep FastAPI modular monolith, SQLAlchemy, Alembic, existing plain CSS and modular JS (the earlier compiled Tailwind proposal is not current runtime). Knowledge service (reviewed revisions, topics/sources), AI interview engine (existing gateway/workers with explicit context/revision grounding), real-time voice adapter, progress service. MySQL local development target, future TiDB TLS; current disposable SQLite tests/preview are not evidence of a working local MySQL setup. R2 private storage, Brevo, Render and AI provider integration are later owner-approved gates; no cloud writes or keys now.
Start with relational retrieval from approved topic/question revisions, source attribution and explicit no-evidence fallback. RAG can later use search/indexing if evidence warrants; no mandatory vector database, extra dependencies or full rewrite. Validate source/AI content as untrusted; prevent prompt injection, unsafe rendering, stale context, cross-user data access, duplicate turns, races, unbounded retrieval and costs. Keep DB transactions short; reserve usage atomically and validate outputs; define per-user/global budget and disconnect/recovery before provider activation. Test MySQL/TiDB compatibility separately from SQLite.
Existing session/turn/evaluation and job schemas are fixed three-question general practice; future role-specific variable length and cross-mode transition require versioned compatible contracts and migrations, not silent changes. Plan relational category hierarchy, stable topic slugs/parent integrity and cycle prevention, revisioned content/source/review relations and user progress/saved questions before DDL. No schema changes approved by this document alone.

## Locked extension milestones
Keep P00-P09 parent phases and all existing P06-A numbers. A11-A22 are owner-approved extension milestones under P06; coordinate admin with P07, final QA with P08, and deployment with P09 rather than renumbering them.
| ID | Scope and exit gate |
| --- | --- |
| P06-A10.8 | Completed local voice QA (fixture/synthetic devices only); physical device/provider and local sign-in gates remain |
| P06-A11 | Learning Hub foundation: inspect existing learning/category/question/article models, six guides and routes; design compatible domain/API/permissions, map navigation and safe read-only scaffold; baseline regression, confirm local DB target before DDL |
| P06-A12 | Categories, nested topics/subtopics: integrity, ordering, stable slugs, pagination and reversible migration rehearsal |
| P06-A13 | Reviewed Q&A bank: revisions, references, content lifecycle, original explanations, review gates, source research and pilot verified content |
| P06-A14 | Dedicated topic learning pages: responsive nested navigation, source display, practice entry links, real progress and saved questions as supported |
| P06-A15 | Dedicated text interview workspace: learning vs realistic modes, owned sessions and safe saved transcript |
| P06-A16 | Adaptive role/topic-specific interviews: reviewed grounding, versioned variable-turn contract, bounded difficulty and evaluation criteria |
| P06-A17 | Text-to-live integration: preserve context/transcript, consent, idempotent transition, fallback |
| P06-A18 | Real-time AI voice provider: evaluate provider, cost and data policy; owner authorization before real calls; secure transport, interruption, captions and reconnect tests |
| P06-A19 | Detailed evaluation and progress: evidence/rubric validation, linked topics, real history, no synthetic/unsupported claims |
| P06-A20 | Admin content management: individual RBAC, source/revision review, publish/withdraw, configuration, cost and audit |
| P06-A21 | Complete responsive UI/UX: all candidate/public/admin routes, accessibility, device coverage, consistency |
| P06-A22 | Integration/security/performance QA: auth, ownership, review lifecycle, provider limits, database concurrency, real device and failure recovery; coordinate P08 release gates |

## Current continuation
Resume at P06-A11.0 baseline and domain-contract inspection, not A10 restart. Existing preview/auth smoke and post-launcher regression evidence are separate prerequisites. A11 is foundation first; taxonomy research and content verification are A12/A13, provider research/selection and costs before A18. No paid provider, .env edits, real transcript transmission, Git commit/push or production deployment authorized. Preserve previous work and do not introduce migrations until plan and rehearsal target are confirmed.
