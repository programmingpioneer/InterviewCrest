# InterviewCrest ? Complete Page Map & Project Organization

> **27 December editorial update:** 12 preparation articles are now published locally (8 fully rewritten, 4 added). The current main product count is **42 distinct views** (26 public, 4 interview, 5 authentication, 7 account/profile), plus 14 HTTP error states. The older tables below are historical where they conflict. New routes: /articles/tell-me-about-yourself, /articles/why-this-role, /articles/virtual-interview, /articles/questions-to-ask. See docs/EDITORIAL_ARTICLES_HANDOFF_2026-12-27.md.

**Owner:** SuFyaN Khan | **Reviewed:** 25 December 2026 (final local QA) | **Release:** HOLD
**Current local preview:** http://localhost:8777/

This is the canonical current page and workflow map. Active design: Editorial Cobalt #1E40AF / Teal #006A61 / Slate #F7F9FD; Plus Jakarta Sans, Inter and Red Hat Mono. Historical implementation notes below are explicitly superseded where they conflict with this current map. Release HOLD; no production approval.

## 1. Page count

| Group | Count |
|---|---:|
| Public information pages | 12 |
| Article directory + 8 individual articles | 9 |
| Interview journey | 4 |
| Authentication | 5 |
| Account workspace | 4 |
| **Main product pages** | **34** |
| Additional error screens | 2 |
| Admin static previews | 12 |
| Developer static preview | 1 |

HTML templates include shared shells, components and historical pages; template count is not page count. The 34 count includes each of the eight published local articles separately, and each session-specific screen once; interview IDs are generated dynamically. Historical alias/routes are listed separately, not double-counted as core pages.

## 2. Public pages ? 21 (available before sign-in)

| # | Page | Route | Main content and function | Source/view |
|---:|---|---|---|---|
| 1 | Home | / | Product headline, interview preview, real illustrative feedback, role quick picks, workflow, preparation articles, Get Started | guest-home.html |
| 2 | Features | /features | Overview of voice practice, role selection, feedback and report | public_pages.py ? guest shell |
| 3 | How It Works | /how-it-works | Step-by-step configure, check devices, speak, review, optional account and progress | public-how.html |
| 4 | Live Interview | /live-interview | Explanation of voice practice with Alex; start interview and articles links | public_pages.py ? guest shell |
| 5 | About | /about | Product mission, preparation gap, practice and improvement | public-about.html |
| 6 | Help & FAQ | /help | Searchable FAQs on setup, devices, score, accounts, support | help.html |
| 7 | Contact | /contact | Contact, password recovery, privacy and device help; live support inbox not configured | contact.html |
| 8 | Privacy | /privacy | Account and practice data, device/camera handling, session access; local draft | privacy.html |
| 9 | Terms | /terms | Local practice terms and limitations of reference-based feedback | terms.html |
| 10 | Cookies | /cookies | Cookie policy and preference information; production legal review pending | cookies.html |
| 11 | Microphone Access | /interview/permissions | Permission troubleshooting and return to interview setup | permission-help.html |
| 12 | Device Setup | /interview/devices | Mic, speaker, optional camera instructions and link to actual Configure | device-guidance.html |
| 13 | Articles | /articles | Searchable/filterable eight-guide directory, topic cards, contextual practice | guest-articles.html |
| 14 | STAR Method & Trade-offs | /articles/star | Ownership, structured behavioral responses and results | guest-article.html |
| 15 | Handling Team Conflict | /articles/conflict | Explain disagreements with shared goals, actions and evidence | guest-article.html |
| 16 | Caching & Stampedes | /articles/caching | Explain cache misses, stampede risks and mitigation | guest-article.html |
| 17 | Production API Bottlenecks | /articles/bottlenecks | Isolate performance issues through traces and measurements | guest-article.html |
| 18 | Encapsulation & Access Control | /articles/encapsulation | Object invariants and well-defined public interfaces | guest-article.html |
| 19 | Five Common Mistakes | /articles/common-mistakes | Avoid weak, vague and unsupported answers | guest-article.html |
| 20 | Clear Wording | /articles/clear-wording | Use precise wording to explain individual contribution and outcome | guest-article.html |
| 21 | Improve Your Next Answer | /articles/improve-your-answer | Turn feedback into specific actions and repeat practice | guest-article.html |

All eight articles use the same reader template with different real local content, examples/checklists and contextual Practice links. The catalog is public and no account is required to read or start a guest practice. Article source lives in app/modules/interviews/guest_content.py; full independent editorial review remains pending.

## 3. Interview journey ? 4

| # | Page | Route | Content and function | Frontend |
|---:|---|---|---|---|
| 22 | Configure Interview | /guest/setup | Search supported job titles, select role, seniority, focus and 1-minute Quick (3 questions), 5-minute adaptive Quick (6 questions), or 15-minute Full Interview speaking budget. English voice, optional camera, actual microphone/speaker checks, summary and Enter Interview Room | guest-setup.html, guest-setup-stitch.css, guest-preflight.js, guest.js |
| 23 | Live Room | /guest/studio/{id} | Alex local voice, neutral lead-ins, speaking/listening animation, optional camera, captions, timed speech-onset answer clock, auto or manual submission, 3 one-minute, 6 five-minute or 14 full prompts, end and score | guest-studio.html, guest-studio-stitch.css, guest-studio-ui.js, guest.js, voice and hands-free scripts |
| 24 | Quick Score | /guest/score/{id} | Immediate reference coverage /100, 12 assessed slots in full interview (2 closing reflections unscored), background coaching, actionable evidence, optional account claim | guest-score.html, guest-score-stitch.css, guest.js |
| 25 | Full Report | /guest/report/{id} | Owned signed-in report, exact transcript/rubric evidence, missing reference points, practice outlines, optional validated AI coaching, repeat and article links | guest-report.html, guest-full-report.css, guest report scripts |

Workflow (one intended product engine):

    Home / Article
      ? Configure (role + level + focus + answer budget)
      ? Check devices ? Live voice practice
      ? Persist answer ? next question ? evaluate saved answers
      ? Quick Score (guest)
      ? optional signup / sign in ? owned Full Report
      ? History ? relevant preparation article ? repeat practice ? Progress

FastAPI guest routes in app/modules/interviews/guest_routes.py; persistence, ownership and timing in guest.py; reference questions and article catalog in guest_content.py; Ollama review adapter in app/integrations/guest_agents.py. SQLite is disposable local preview data; no production database migration. AI feedback is available where reviewed; a coverage percentage is not a proven hiring prediction or calibrated semantic score. The clock starts when speech begins, not during question playback/thinking. Camera optional.

## 4. Authentication ? 5

| # | Page | Route | Content and function | Frontend |
|---:|---|---|---|---|
| 26 | Sign In | /login | Email/password, secure local session, resume requested report, forgot password | login.html |
| 27 | Sign Up | /register | Name, email, password, terms, initiate email verification | register.html |
| 28 | Verify Email | /verify-email | Issued OTP input and verification, continuation to sign in/report | verify-email.html |
| 29 | Forgot Password | /forgot-password | Request account recovery; neutral response | forgot-password.html |
| 30 | Reset Password | /reset-password | New password with valid recovery token | reset-password.html |

Local signup/OTP/sign-in/report return verified using synthetic accounts. Real Brevo email delivery and production security audit are pending. No inactive Google/GitHub buttons are displayed. Auth templates share existing CSS/JS and app/modules/auth; preserve exact form IDs and server validation.

## 5. Account workspace - 4 (signed-in only)

| # | Page | Route | Content and function | Frontend |
|---:|---|---|---|---|
| 31 | Practice History | /guest/history | Owned attempts, local date/time, role, duration, searchable filters, actual coverage, report links, repeat and comparable changes | guest_routes.py |
| 32 | Profile | /profile | Verified identity, saved editable name and target role/experience, Configure defaults; no CV upload | account-profile.html, account_pages.py, account-workspace.js |
| 33 | Settings | /settings | Account information, current-password change, session revocation, browser voice preferences, device check/privacy links and sign out | account-settings.html, account_pages.py, account-workspace.js |
| 34 | My Progress | /my-progress | Real owned totals, captured answers, compatible score trend, demonstrated/missing reference points, suggested practice and report links | guest_routes.py, connected_web.py |

All four canonical account pages are authenticated. The verified-session shared navbar displays initials, account name/email, Profile, Interview History, Progress, Settings and Sign Out; guests retain Sign In. Account preference migration 0012 was rehearsed on disposable SQLite and the single additive table was applied solely to the backed-up metadata-created local preview. No production migration. Retired Dashboard routes /dashboard and /role-interview/dashboard redirect to /guest/history after sign-in, or login for guests. Legacy role/topic progress/history remain compatibility views for earlier records; do not remove them or reintroduce a duplicate dashboard.

## 6. Additional error screens

| Screen | Route/state | Function |
|---|---|---|
| Page Not Found | HTML 404 | Explain broken/missing link; return to practice/support |
| Server Error | HTML 500 | Safe failure message and recovery navigation; no private stack trace |

404 checked in browser; HTML and API 500 behavior reproduced in a disposable test app with safe no-store/anti-framing/security response headers, no live server failure triggered.

## 7. Admin Studio ? static previews, not live backend

Base local preview URL: /v2-static/studio-preview/

| Page | File | Intended content / action |
|---|---|---|
| Category Manager | categories.html | Category list, edit and review |
| Topic Manager | topics.html | Topic metadata, filters, editing |
| Question Bank | question-bank.html | Interview prompts, rubric and source fields |
| Source Manager | sources.html | Content sources and verification workflow |
| Content Editor | content-editor.html | Draft/edit/preview |
| Review Queue | review-queue.html | Approve/reject publication |
| User Management | user-management.html | User/role access management |
| AI Configuration | ai-configuration.html | Model and evaluation configuration |
| Interview Analytics | interview-analytics.html | Interview performance/usage metrics |
| Cost Management | cost-management.html | Model usage and budget controls |
| Audit History | audit-history.html | Activity, governance and access history |
| System Health | system-health.html | Service and job health |
| Developer Preview | developer.html | Design system and route/component examples |

These 13 static files returned HTTP 200 on the local preview. They do not prove complete administrative functionality. Admin overview /preview/admin currently returns 404 on port 8777 (the earlier design-only app on another port served it). Real CRUD, RBAC, publication, audit and production analytics are pending. Do not expose static admin/developer previews in production.

## 8. Historical routes and duplicates ? preserve records

| Route | Current role |
|---|---|
| /learning, /learning-hub, /learning-introduction, /saved-topics | Redirect to /articles |
| /topic-interview | Redirect to /articles |
| /role-interview, /interview/setup | Signed-in historical role setup; anonymous role entry redirects to /guest/setup |
| /role-interview/dashboard | Historical dashboard alias |
| /interview/history, /role-interview/history, /topic-interview/history | Retained historical history views |
| /role-interview/progress, /topic-interview/progress | Retained historical progress views |
| /saved-questions | Historical saved-question workspace |
| /interview/room/{session_id}, /role-interview/room/{session_id}, /topic-interview/room/{session_id} | Existing historical owned room route variants |
| /interview/results/{session_id}, /role-interview/reports/{session_id}, /topic-interview/reports/{session_id} | Existing historical owned report route variants |

These paths are not additional independently designed core pages. Do not delete or redirect saved report IDs blindly. The current product workflow is guest-first. Preserve legacy record ownership and compatibility routes. Canonical history and progress display owned guest practice; dashboard stays retired.

## 9. VS Code folder arrangement (actual local structure)

    InterviewCrest/
      app/
        templates/        Active HTML views and shared shells
        static/           Active CSS, JS, fonts, images, local design assets
        modules/          Domain modules (auth, interviews, learning, evaluation, admin...)
        api/              Web/API router composition
        core/             Security/configuration
        db/               SQLite/SQLAlchemy models and access
        integrations/     AI, mail, external-service adapters
        connected_web.py  Connected preview composition
        local_app.py      Local application factory
        public_pages.py   Public route content
        page_errors.py    HTML error handlers
        seo.py            Metadata, robots and sitemap
      design/             Original approved visual references; not runtime
      docs/               Requirements, architecture, roadmap and this page map
      migrations/         Alembic database migration history
      scripts/            Launchers, generators and QA scripts
      tests/              Python regressions
      static/             Tracked original historical logo/favicon assets
      legacy_reference/   Inactive old root application preserved locally, ignored by git
      .vscode/            Local Explorer grouping and search/cache visibility
      .venv/              Installed local Python environment (hidden in Explorer)
      .env.v2.example     Current configuration template
      requirements.txt    Python dependencies
      alembic.ini         Migration configuration
      README.md           Project entry and safe startup
      AGENTS.md           Developer working and acceptance rules

Active source paths and imports were intentionally not renamed: routes/templates/assets still resolve, and existing dirty work is preserved. VS Code Explorer file nesting groups public/auth/guest/candidate/help/legacy templates by their shells, styles/scripts by their main file and QA utilities by launcher. Expand groups to inspect individual files. Generated caches and .venv are hidden; not deleted. Root inactive main.py, auth.py, database.py, index.html, dashboard.html, admin.html, .env.example and original interviewcrest.db were moved as a byte-verified local-only archive. The two tracked historical static assets were retained and copied for reference. The archive must never be deployed or committed. Archive contains original private database/reference material and is excluded from git/search. No secrets are included in this document.

## 10. Next priorities and release status

1. Final local checkpoint and owner's physical microphone/speaker/camera acceptance trial; no new feature work without direction.
2. Independent human rubric calibration, full security audit in isolated environment, and documented intentional unavailable functions.
3. Staging integration is explicitly on HOLD: TiDB, real Brevo email, shared quotas/workers, production infrastructure and load checks require separate owner approval.
4. No GitHub push, deployment, schema migrations, resource creation or port 8774 changes.

Current engineering detail: FULL_REFERENCE_SCORING_2026-12-25.md, ARTICLE_PRACTICE_2026-12-25.md, NATURAL_INTERVIEW_QUALITY_2026-12-25.md, PRODUCTION_READINESS_2026-12-25.md, THREAT_MODEL.md. Final QA and checkpoint evidence is recorded in FINAL_LOCAL_QA_2026-12-25.md (226 Python tests, seven JavaScript fixtures, 450 responsive layout checks).

## Historical implementation notes (superseded where inconsistent with current map)

### Post-organization verification (same local application)

- Archive: SHA-256 hashes verified for all 8 moved inactive files and 2 copied historical assets; original tracked brand assets retained. Git ignores the local archive. Active app/template/static/script paths and local preview database not relocated.
- VS Code: JSON settings validated with 16 file nesting groups; reload window if Explorer has not refreshed.
- Full Python regression: 142/142 passed.
- All six Node fixture scripts passed. Camera fixture initially failed because its mock button lacked the DOM querySelector and timer cleanup API; updated only the test harness to mirror the actual DOM and assert pending/on/off label changes. Real camera runtime code was not changed.
- Browser: 64 actual desktop/mobile page layouts across 32 public/auth/account routes passed, no page errors or horizontal overflow. Additional simulated camera enable/disable verified stream cleanup and aria state.
- No active preview server restart, production writes, Git push or release changes. Existing uncommitted work preserved.
- Evidence: %USERPROFILE%/Downloads/InterviewCrest-File-Organization-2026-12-24.

### Approved global visual system
Soft Editorial now applies to all 35 main pages: Cobalt #1E40AF (hover #00288E), Paper Slate #F7F9FD, Deep Slate #181C1F and teal #006A61 for voice/feedback. Existing Plus Jakarta Sans, Inter and Red Hat Mono retained. Navbar Sign In/Get Started and real page links preserved. Global theme verification: 142 Python tests, 370 browser layouts, 8 actual 200% zoom routes and simulated guest voice to owned report/history passed. Admin static previews are still separate. Design contract updated in PRODUCT_PLAN_2026-12-24/04-UIUX-ARCHITECTURE.md; no backend changes.


### 2026-12-25 owner update
The former candidate Dashboard is retired: active product page count is now 34. /dashboard and /role-interview/dashboard are compatibility redirects to authenticated /guest/history (or login for guests). Sign In and Sign Up remain visible for every visitor; guest practice, saved reports, history, progress, profile and settings are retained. Dashboard-specific renderer/template/script and static dashboard export were removed from the active tree; original files are backed up locally. No database changes.


### 2026-12-25 design rollback
Owner selected the previous Royal Blue (#2563EB), Premium Navy (#0F172A), slate-white UI instead of Editorial cobalt/teal. Existing Plus Jakarta Sans, Inter and Red Hat Mono retained. Current navbar remains Sign In and Get Started, with registration accessible on auth/score pages. Dashboard remains retired. Restored the pre-Editorial landing markup and 33 visual style files from verified local backups; no backend or saved-data rollback.


### December 23 original landing reference restored (owner correction)
Source: design/landing-1223 desktop/mobile exports and preserved December 23 restored desktop capture. Original blue gradient hero, Rehearse The Real Interview headline, navy Alex role preview, and three-step practice layout reinstated. Preview pills display the actual server-curated questions and Start Answering opens the selected role setup. The earlier rebuilt Editorial/Professional hero is not the approved design. Navbar remains the latest approved Sign In / Get Started; real score, login, report and history flow preserved. No mock interview scores, duplicate dashboard or stale data restored.


### December 23 complete journey reference reinstated (25 Dec 2026)
Original reference folders: design/landing-1223, guest-setup-1223, studio-1223, quick-score-1223, login-1223, auth-flow-1223, full-report-1223, articles-1223. Landing: original gradient with role-dependent navy Alex preview. Configure/score/report: original pale blue gradients and cards. Studio: original illustrative local portrait with actual voice activity, candidate camera, transcript and scratchpad. Auth: original split navy layout, actual email-only forms. Article catalog/reader: original header/banner and guide navigation; actual 8 guides across 4 categories. Account/history/profile/settings/progress and public/help/legal pages preserve existing original blue styling and live routes. Dashboard remains retired and both old URLs redirect to practice history. Latest navbar links Sign In and Get Started remain visible. No old mock scores or unavailable OAuth fields restored. Same session ID is preserved from Quick Score through sign-in/signup to owned Full Report. Original visual refs remain untouched. Browser verification: 34 pages x 10 viewports = 340 layouts; synthetic voice response persisted and report + history opened. Real physical microphone was not re-tested during this pass. Release HOLD; no push or deployment.


### Latest UI restored (25 December, owner direction)
The owner cancelled the December 23 visual rollback. The active design is the last approved Edition/Editorial Cobalt and Teal UI from the pre-rollback source backup. Original Plus Jakarta Sans, Inter and Red Hat Mono fonts remain. Previous Dec 23 notes above are superseded for design only. Dashboard removal, Sign In/Get Started navbar, exact report-intent linking, login destination, data and backend remain unchanged. No old mock controls restored.

## Exact Stitch authentication handoff (2026-12-26)
Sign In and Sign Up use login-exact.html and register-exact.html; Verify Email uses verify-email.html ported from the latest seven-screen Stitch export. The three share the exact auth layout, actual sign-in/signup/verification and safe report continuation. Six-cell OTP shown only with issued challenge. Preview email simulated, request another code through signup; Google OAuth not configured. See STITCH_EXACT_SIGN_IN_2026-12-26.md and STITCH_EXACT_VERIFY_EMAIL_2026-12-26.md.

## Full Report 2026-12-26 Stitch implementation
The current owned /guest/report/{id} renders guest-report-exact.html and guest_report_view.py. Five source exports combined in ten single-page report categories. Reference coverage, saved transcripts, literal capture metrics and optional lighting observations only. Source mock scores, emotion/face inference, fake benchmarks and timestamps excluded. See STITCH_EXACT_FULL_REPORT_2026-12-26.md.

## Owner-approved compact density (26 December 2026)
All eight newly implemented Stitch page templates now load shared app/static/stitch-density.css. Keeps original layout, palette, local fonts, icon sizes and working routes; adjusts hierarchy and whitespace only. Desktop at 1366x768: Home display 54px to 42px, section headings 36px to 28px, card titles 20px to 18px; Configure 44px to 30px; Sign In/Sign Up 27/28px to 24px. Home height 4424px to 3800px; Configure 2232px to 2038px. Auth still fits 768px initial viewport. No root font scaling or hidden overflow; body reading size and usable controls retained. Full Report ten categories share compact typography. Actual Edge browser: 221 checks (17 states x 13 viewports; 320, 360, 390, 430, 768, 1024, 1280, 1366, 1440, 1920 widths plus 844x390, 1024x600, 683x384 short/zoom-equivalent layouts); zero horizontal overflow/clipped controls or page/static resource errors in matrix. Synthetic interview -> score -> signup -> OTP -> login -> same report and all category buttons verified. 30 focused Python regression tests passed. Desktop and mobile screenshots locally saved in Downloads/InterviewCrest-Compact-UI-2026-12-26. Physical devices and actual browser zoom not re-tested. Backend, database, existing preview process, release HOLD and 8774 unchanged.

## Responsive hierarchy refinement (26 December 2026, afternoon)
Owner requested larger logo and selective visual emphasis rather than uniformly small UI. The eight latest Stitch pages load stitch-density.css?v=4. Desktop logo is 232 CSS px; narrow screens scale to available room without overlap; source artifact crop preserved. Home headline up to 48px, page titles up to 32px, score numbers and live questions prominent; cards and secondary copy remain compact/readable. Mobile header uses two columns where space permits and a four-step wrapped layout; 320px can wrap actions naturally. Configure seniority cards become accessible horizontal choices on small displays, focus and role buttons have 44px targets, report evidence badges stack on narrow phones. Exact source theme, real data, backend, preview process and release HOLD unchanged. Playwright Edge final result: 374 responsive layouts, 17 states x 22 viewport sizes (320 through 2560 CSS px, intermediate tablet/desktop widths and short landscape/683x384 layout equivalent), zero measured horizontal overflow, clipped main controls, header link collisions, or page/static errors. Four touch emulations (320,390,430,768) passed role/focus selection and submit reachability; 30 focused Python tests passed. Desktop and mobile screenshots visually inspected; captures saved in Downloads/InterviewCrest-Responsive-Polish-2026-12-26. Physical devices and actual browser zoom not re-tested. No deployment.

## Mobile icon navigation (26 December 2026)
Owner requested mobile bottom account navigation and screenshot-style dropdown. Shared verified account state renders a fixed Profile, History, Progress, Settings bar only after authenticated server response on public browsing/account routes, with active route, local Lucide SVG symbols, accessible labels and safe-area/footer clearance. Existing full profile avatar disclosure and Sign Out retained; desktop navigation untouched. Mobile header uses a compact hamburger and icon menu, preserving real links and guest sign-in/practice options; active section hash is checked so both landing anchors are not falsely selected. Dedicated configure/live/score/report/auth journey layouts remain focused, without fixed account shortcuts. Existing partial History/Progress navigation preserves and updates selected tab. Source changes: shared-nav.js, mobile-nav.css, public-content-nav.js asset whitelist, guest-home/guest-base/public-base/profile/settings templates. Browser QA: 252 guest/authenticated route-width combinations across 12 viewports (320 through 1920 CSS px plus short landscape and 683x384 equivalent), zero measured menu overflow/bottom bar clipping/page errors; signed-in History -> Progress, menu Escape focus, actual signup/OTP/login, avatar dropdown and logout confirmed. Screenshots in Downloads/InterviewCrest-Mobile-Navigation-2026-12-26. Physical mobile not re-tested. Release HOLD, no backend/database change or deployment.

## Full Report detail completion (26 December 2026)
Third Stitch export adds separate Confidence & Delivery, Accuracy Agent, All Questions and History detail layouts; stress/expression links updated. Eleven working categories, owned sessions only, actual evidence, explicit unavailable measurements and shared loading skeleton for eight current screens. Reference source and tests: docs/STITCH_EXACT_FULL_REPORT_DETAILS_2026-12-26.md.

## Content-shaped skeletons across the active website (26 December 2026)
Owner requested visible content skeletons on every page, including immediate local loads. Fourteen active full-page templates now load stitch-loading.css?v=4 and stitch-loading.js?v=5 before first paint, covering all 34 active product routes and the shared error shell. A short bounded entrance transition captures actual layout geometry (heading lines, cards, inputs, buttons, images and chart outlines) without copying text, credentials, or report data. Shapes appear in the content area while the main layout is retained, replacing placeholders when ready (approximately 320ms minimum, 650ms cap after mount; reduced motion uses static shapes). Real navigation, form/background feedback and interview waiting states retain their previous meaningful status and Retry controls. Missing measurements remain explicit after loading, not endless skeletons. Full Report's eleven real category buttons trigger their own shape-based panel transition, preserving tab selection and URL. Public/account partial navigation allows the loading assets and mounts a new skeleton without full document reload. Live active calls are not obscured. JavaScript-disabled fallback reveals actual content; reduced motion verified.

Verification: 140 actual Edge page-layout checks (34 active pages + 404, 4 sizes: 320, 390, 768, 1366), 11 report category switches and real History -> Progress partial navigation passed with no page errors. Final shape-only refinements checked on 24 desktop/mobile page states; login/home/reader/report screenshots in Downloads/InterviewCrest-Page-Skeletons-2026-12-26. 38 Python regression tests passed. Physical-device and 500 error injection not performed; 500 uses the same verified public shell. No backend or database changes, no server restart required, release HOLD.

## Complete feedback with absent or partial answers (26 December 2026)
Owner showed a completed Frontend Developer session with 3 planned questions and zero saved answers, which had blank chart and assessment areas. New presentation helper guest_report_plan.py fills actual planned question slots without altering saved answers or scores. Quick Feedback now contains planned question cards, inspectable Q slots in all three graphs, neutral dashed/unassessed states, rubric-specific assessment and practice guides, and signed-in-aware report CTA. Full Report shows all planned questions, even unanswered, with separately labeled planned criteria, missing transcript/measurements, actual captured evidence where available, and complete chart/agent/history layouts. Real 0 is distinct from null/unassessed; like-for-like history has a labeled future repeat slot when no comparable result exists. Guest previews hide answer-derived follow-up prompts/criteria until owned full-report access. All new content escaped; actual user record untouched. Shared page skeleton entrance is now 440ms, shimmer 1.65s, selected visual transitions 300ms; reduced motion respected and no interview clock, server or model timing changed. Isolated and live QA verified empty, partial and actual-zero attempts, all 11 report tabs, 182 responsive layouts, chart controls and ownership. 41 focused Python tests passed including redaction and null/zero checks. Final preview restarted safely using existing disposable database, release HOLD; 8774 untouched. Visual evidence: Downloads/InterviewCrest-Complete-Feedback-2026-12-26.

## Site-wide typography and high-resolution logo (26 December 2026)
Owner requested another full typography review and a sharp logo. Added shared stitch-type-scale.css (v2), linked across fourteen active page shells (34 product pages plus error shell). The approved design and font families are retained; desktop Home headline 48 to 44 CSS px, public informational titles formerly up to 54 now capped at 34, account headings 40 to 34, configure/score/report titles 32 to 30 and auth form titles 26 to 24. Body/article text, readable metrics, input targets and navigation sizes remain intentional; mobile editable inputs use readable 16px. Existing 237x69 low-resolution logo screenshot is replaced on eight exact-screen templates by a transparent high-resolution SVG presentation of the same original 1600px brand artwork, including dark Interview and blue Crest. Original image files preserved. Live Room mobile header retains remaining timer and End Interview, with redundant total suppressed only at <=430px to preserve logo space. Existing higher-resolution shared public/account mark and live wordmark remain. Content-only navigation whitelist updated; skeletons and actual AI/session behavior unchanged.

Evidence: 70 baseline font/geometry measurements; 312 final page layouts for 21 public pages, 4 auth pages and 404; 240 subsequent journey/account/report-category layouts (9 pages and 11 report category states x 12 viewports). Total 552 successful final responsive checks, 320–1920 CSS px, short landscapes and 683x384 zoom-equivalent; zero measured horizontal overflow/clipped main controls, page or static-resource errors. Signup/OTP/signin to same report, report tabs, History -> Progress partial navigation and HD logo natural dimensions verified. Real local 8777 logo screenshot at DPR 2 and sampled desktop/phone UI captured in Downloads/InterviewCrest-Typography-2026-12-26. 41 focused regression tests passed. Physical device and actual OS/browser zoom not re-tested. Existing local production-like preview and data preserved; isolated 8776 stopped, 8774 untouched, release HOLD, no deploy.

## Exact Stitch workspace Interview History (26 December 2026)
Fourth export source: stitch_redesigned_landing_page_upgrade (4).zip / interviewcrest_workspace_interview_history_desktop/code.html and screen.png. Original hero, telemetry strip, dark growth ring, trajectory chart, format pills/search, two-column card grid and empty view ported, with locally compiled scoped utilities and responsive typography. Shared verified avatar/mobile account bar preserved; desktop uses source workspace navigation, sharp owner logo and New Practice. No remote scripts or fonts. Missing Material Symbols ligatures replaced by local SVG equivalents. The canonical private /guest/history now renders guest_archive.py + guest-history-exact.html and guest-history-card-exact.html. Existing ownership query preserved; no schema changes. All saved sessions remain, with actual mode/date, question count, captured time, actual score or unassessed, evidence labels, pace/filler tokens, optional lighting observations. Comparable group excludes unrelated, partial, pending, ambiguous-time, different-plan or unknown-version records. Graph and growth use genuine same-plan results only; baseline/empty states remain visible without fake data. Mobile chart has readable tick labels and equivalent date/score links, responsive one-column cards. Actual Quick Score button now opens /guest/score/{id}?preview=1 for an already-owned report; the existing no-query redirect after claim remains unchanged. Full Report and Retry Track link to the same saved report and settings. No guest transcript disclosure; separate account denied. Source-specific CSS/JS are explicitly allowed in content-only history/progress navigation, with existing skeleton and search filter updates in place. Existing /my-progress and earlier history destinations preserved.

Verification: Red/green archive ownership, true zero versus unassessed, compatible trend and saved Quick Score route tests. 251 Python tests passed after updating a stale prior Full Report markup assertion to validate all 14 actual question IDs and first-detail expansion. Headless Edge 78 final responsive checks (empty, 4 saved sessions, two format filters, no matching search, saved Quick Score; 13 viewports including source width, short landscapes and zoom-equivalent), plus 30 final mobile refinements. Zero measured overflow, clipped main controls, desktop header collisions, missing icon ligatures, page or static errors. Real local signup/OTP/login, four actual test sessions covering 1/5/15-minute modes, claims, filters, skeleton mount, content-only History/Progress, saved Quick Score, owned Full Report, Retry Track, unauthorized denial all passed. Physical devices/actual browser zoom not re-tested. Screenshots in Downloads/InterviewCrest-Workspace-History-2026-12-26. Preview restarted safely on 8777 after confirming zero active interviews and reusing same DB; HTTP 200 home, anonymous history 303, new CSS 200. Release HOLD, no push/deploy/production changes; 8774 untouched. Next approved sequence: My Profile & Settings, Public Candidate Profile (private by default), Navbar Profile Popover.

## Exact Stitch My Profile & Settings (26 December 2026)
Source fourth Stitch export interviewcrest_my_profile_settings_desktop/code.html and screen.png. Source hero, dark private account panel, original abstract cover, edit profile/social form, calibration, password, device checks, notification information, active sessions and privacy panels ported as a responsive combined page at /profile and /settings. Source sample person, mock data, gaze/ASR and unverifiable device claims excluded. Current owner HD logo and verified shared avatar, authentic mobile bottom navigation, section shortcuts, original fonts/palette, compact labels and content-shaped skeleton retained.

Backend: additive candidate_workspace_profiles table (Alembic 0013, guarded downgrade; explicit existing-disposable-preview initialization, no production DDL). Private profile handle (unique normalized), headline, location, bio, HTTPS social links, domains, weekly practice goal, prep focus, name/role/level preferences, and 1/5/15-minute default duration persist. Explicit Configure article/retry/query duration wins. Uploaded photos/covers JPG/PNG/WebP only, bounded 4 MiB exact endpoints, validated pixel/format/frame limits with Pillow 13.0.0, metadata stripped and re-encoded to bounded WebP, private owner-only read/delete with no-store. Initials and optimized original cover fallback; real avatar now shown in authenticated navbar after upload, removed on delete/logout. Actual session expiry list, single other-session revoke, revoke-all-others, existing password update with signout/recovery, real device-check link and local voice preferences. Public profile visibility remains off; sharing implemented in next screen. Email change, live email alerts/digest, 2FA and permanent account deletion are honestly unavailable pending verified identity/delivery/deletion workflows. No pretend toggles, 90-day deletion claim or biometric scores.

Verification: 256 Python regression tests passed (includes private profile persistence, duplicate handle, URL validation, owner/origin isolation, duration overrides, media validation/removal, actual session revocation, additive migration preserving existing rows and guard; updated old schema count and retired account-session script assertion to new validated implementation). Actual Edge disposable browser signup/OTP/signin, save + reload profile, actual cover/avatar upload and header avatar, duration preference and explicit override, private media denial, both session revoke workflows, password mismatch/correct update and re-login passed. 52 responsive checks across four states x 13 widths (320–1920, source width, short landscape and zoom-equivalent), then 20 final mobile/refinement checks: no horizontal overflow, clipped main controls, header collisions, page or resource errors. Final screenshots in Downloads/InterviewCrest-Profile-Settings-2026-12-26. Real physical devices/actual zoom not re-tested. Verified private backup before 8777 restart, existing user/guest/session/preference row counts unchanged after additive table creation; SQLite quick_check OK, zero existing public profiles. Home HTTP 200, unauthorized profile 303, latest CSS 200, local Ollama preserved. Release HOLD; no production/migration/deploy/push, 8774 untouched. Next: Public Candidate Profile with explicit opt-in and selected report highlights; then upgraded navbar popover.

## Exact Stitch Public Candidate Profile (26 December 2026)
Public route /u/{handle}, owner preview /profile/public-preview and profile sharing controls at /profile#public-sharing-panel. Explicit opt-in, initially private and individually selected completed sessions (maximum 30); no existing profiles published. Public summary of selected sessions with actual reference coverage, matching score trajectory, measured pace/fillers and optional lighting, not fabricated readiness or emotion metrics. No email, transcript, private session IDs or raw recordings. Images only visible while public; disable revokes access, no-store/noindex. Source cover, hero score ring, preparation panels, four review panels, trajectory, shared cards and copy/device share dialog; responsive and geometry skeleton. 263 regression executions and 52 final Edge responsive checks passed; synthetic publish/copy/revoke verified. Local backup and existing data preserved; localhost 8777 only. See STITCH_PUBLIC_PROFILE_IMPLEMENTATION_2026-12-26.md. Release HOLD; next Navbar Profile Popover.

## Exact Stitch Navbar Profile Popover (26 December 2026)
Source 320px identity, avatar, Latest/Growth/Runs snapshot, profile handle, Settings, Interview History count, Configure New Session and Sign Out from fourth export, plus existing My Progress. My Profile opens private candidate preview; Settings edits owner workspace; mobile bottom navigation retained. Owner-only lazy /api/v1/auth/navbar-summary, actual comparable growth, N/A, skeleton/retry and request cancellation; no identity API changes. Shared navbar stylesheet included across existing shells. 265 regression executions, node syntax check and 65 final Edge responsive checks passed, including real signup/login, actual saved sessions, avatar, error retry, all menu destinations, Escape, outside dismissal, content-only History/Progress and logout. Local preview 8777 verified, data and existing private profile preserved; release HOLD. See STITCH_NAVBAR_POPOVER_IMPLEMENTATION_2026-12-26.md. All four source workspace screens implemented; next recommended real user acceptance across the full guest-to-owned report and public sharing workflow.

## Stitch public export 5 - Capabilities (26 December 2026)
Updated /features from fifth export original capabilities source. Interactive four-perspective inspector grounded in real illustrative Data Analyst reference score (67/100, 2/3), optional camera, real 1/5/15-minute Configure links, signed-in only latest/comparable growth, and existing header/footer/popover/skeleton. No unsupported biometric/ASR/hiring claims, no mock profile or false scores. Four focused Python tests, 42 browser layouts plus 13 final hero widths pass; verified local 8777 and preserved existing data. Whole-site E2E deferred by owner. Next dedicated Role Tracks, Feedback/Scoring, Articles Directory, Guide Reader. See STITCH_PUBLIC_EXPORT_5_2026-12-26.md.

## Stitch public export 5 - Role Tracks (26 December 2026)
New dedicated public /role-tracks route, original source grid and dark role chooser. All 12 real supported role prompts and reference checks, domain and search filtering, entry/mid/senior badges, actual Configure role slug and selected experience level; native related-role chooser exposes all five supported levels. Product Designer/arbitrary custom role generation not silently mocked. Updated Home Roles and Browse All Roles, Capabilities nav, exact shared footer, SEO allowlist, and mobile shared navbar. Seven focused Python tests and 44 final browser checks passed; all 12 CTA destinations selected the actual role and level. Existing data verified unchanged, 8777 live. With public candidate profile and Role Tracks added, the previous 34-main-page inventory now includes 36 distinct main screen types (public profile owner preview is the same screen type, dynamic report URLs not double-counted). E2E deferred by owner. Next Feedback & Scoring.


## Stitch public export 5 - Feedback & Scoring (26 December 2026)
New /feedback dedicated public page: four real reference-checker examples, evidence and improvement, Quick/Full report comparison, formula and optional camera caveats. Shared navigation and SEO. Eight focused Python tests, 52 browser layouts passed. 37 main screen types now; whole-site E2E deferred. Next: Articles Directory. See STITCH_PUBLIC_EXPORT_5_2026-12-26.md.


## Stitch public export 5 - Articles Directory (26 December 2026)
Existing /articles redesigned from fifth export: eight actual guides, STAR featured article, curated rail, combined category and search, exact article practice link into Configure with visible context. Ten focused Python tests and 48 actual browser layouts passed; all eight reader and practice links verified. Main screen count unchanged. Next Guide Reader. Whole-site E2E remains deferred.


## Stitch public export 5 - Guide Reader (27 December 2026)
All eight /articles/{slug} readers ported from source: left nested searchable navigation, five actual lesson/outline/example/practice sections and real article-specific CTAs; technical example snippets retained, local Helpful/copy/checklist, mobile collapse. 11 focused Python tests and 131 browser layouts passed, including all 8 practice links and actual question preview plus explicit 5m selection. No additional screen type. All five latest public export screens implemented. Whole-site E2E remains HOLD per owner.


## 2026-12-27 local navigation, camera and reader checkpoint
- Shared canonical navigation; old inactive public templates archived under legacy_reference/retired-2026-12-27. My Profile opens /profile/public-preview; Settings opens /settings, with explicit private/public sharing. Old My Progress links removed from header popover and mobile navigation; legacy route/data retained. Configure places avatar after Start Session.
- New guest sessions require local camera test before entry and automatically connect after explicit permission. No live camera-off toggle; camera loss pauses voice and requires reconnect. Camera preview/lighting remain local; no facial or emotion score is inferred. Physical-device trial still required.
- Article reader: real authenticated Helpful toggle and count via /api/v1/articles/{slug}/helpful. Idempotent per-account vote, shared totals, stable scroll; guest sees count and explicit sign-in action. Local additive table article_helpful; migration 0015 not applied to production. Clean publisher/guide byline.
- Verification: prior 272 regression tests passed, plus new Helpful API test; focused browser checks passed for desktop/mobile account links, Helpful persistence/scroll, guest prompt, Configure alignment and simulated required camera/reconnect/end call. Final updated E2E results recorded separately. Release HOLD; no push/deploy. 8774 untouched.

- Final display polish: removed redundant Camera required/ crossed-video badges from active public pages, Configure and Live Room. Camera test, permission gating, reconnect and local-only behavior preserved. Articles masthead centered with CTA and meta; filter and search unchanged. 24 active pages checked, 11 responsive masthead sizes and required camera flow passed.

- Retired old standalone /live-interview intro (one fewer public screen). Navbar Studio now goes directly to /guest/setup, including mobile; legacy URL 308 redirects, removed from SEO inventory; original file archived with hash. Four public/SEO tests and desktop/mobile browser navigation passed. No production changes.

## Legal & Contact (27 Dec 2026)
- Source: interviewcrest_legal_contact_desktop.html (exact archived source + SHA256 under legacy_reference/stitch-legal-contact-2026-12-27). Active template stitch-legal-content.html; shared route renderer app/public_legal.py, local CSS/JS stitch-legal. Four routes /privacy, /terms, /cookies, /contact share the reference's centered header, four topic anchors, sticky desktop topic sidebar, collapsible mobile topics, real support form. Direct route links focus their corresponding section. Old standalone templates archived.
- Copy reflects actual current local product: camera test/preview and lighting stay in browser, supported local speech recognition produces saved text, local AI reviews text, guest expiration 24h, authentication 12h, private by default with explicit publish/revoke, reference scores not hiring decisions, no unmeasured facial/emotion scores. No fake SLA/email/account-deletion claim; draft policies pending owner/legal review before production.
- Support requests: POST /api/v1/support/tickets, strict bounded validation, same-origin, peer/email rate limits, idempotency key, opaque ticket identifier, private local support_requests table; no read API/no external delivery. Migration 0016 additive and guarded; no production migration. Support email uses only configured IC_SUPPORT_EMAIL; otherwise form + Help links. Operator review workflow and email delivery pending. QA submitted only synthetic requests in isolated 8776 DB.
- Verification: 44 fresh responsive route checks, desktop/mobile section navigation, actual persisted support request, no browser errors. 10 focused regression tests and isolated migration guard passed. All 275 Python regression tests passed (113.78s). Live 8777 confirmed all four routes HTTP 200, SQLite quick_check OK and existing data intact. Release HOLD; 8774 untouched.

## Final mobile-first and account feedback checkpoint (27 Dec 2026)
- Mobile navigation: full-width phone sheet, backdrop, active icon links, Escape/close, tablet layout and three account dock destinations. Removed phantom header row, compact recovery headers, phone-first capability cards, article search-first filters and 44px action targets. Live call dock fixed to bottom on phone/short landscape; real microphone/camera gate, answer save and End Call preserved. Full Report uses original swipeable icon tabs above summary on mobile and expandable All 11 sections grid; desktop still shows original tabs after summary. Background report patch restores selected tab and expansion state. No native category dropdown.
- Visual review: screenshots of 28 public/auth/setup/404 states and rendered dynamic report/account/voice states at 398x650; 771 layout checks incl 14 viewport sizes and 18 E2E flows, 75 internal links, no failures or browser errors before latest privacy/feedback refinements. Additional 14 500-error fixtures, six menu states and all 11 sections across four mobile widths passed.
- Public profile now shares only name, username, selected completed interview summaries and aggregate coverage derived from selected sessions. No user avatar, cover, bio, socials, location, goals, voice/camera observations or private transcripts. Public image paths always return 404. Owner private profile storage preserved. Private preview is the actual shared-surface preview, with clear manage-sharing action. Legal/consent copy updated.
- Shared toast UI on all 14 active shell templates (public route shell serves multiple pages); success/error notifications, real pending indeterminate top progress, original inline statuses retained. No artificial report category loading/refresh. Normal sign-in opens Homepage; explicit authorized report/history/article/profile intents are preserved. Scoped QA: 36 regression tests and actual browser login error/success, pending progress, public share/revoke, Helpful and Support request toast verified. Final updated dynamic E2E rerun and full regression logged separately; 32 toast geometry and dismiss checks across eight active routes passed.
- All local data preserved, preview 8777 restarted. Release HOLD; 8774 untouched. Real-device checks remain separate from synthetic browser fixtures.

Final follow-up evidence: 276 regression tests passed. 18 end-to-end workflows and 75 internal links passed; 771 layout states, including 66 intentionally horizontally scrollable report category states independently rechecked with every active tab reachable and full expanded grid within viewport. 378 fresh public/auth/404 layouts passed after global toast changes; 14 error-500 viewport fixtures and 32 toast geometry/dismiss checks passed. Raw E2E JSON retained and FINAL_REPORT_CHIP_RECHECK.json + FINAL_ACCEPTANCE_SUMMARY.json document the resolved flags. Zero unresolved layout failures and zero browser errors in tested states. Live 8777, original data preserved; no deployment.


## 27 Dec readability and compact visibility
- Shared ic-reading-polish.css loaded by all 14 active shells; original approved structures, fonts and cobalt/teal brand preserved. Purpose-specific soft backgrounds, darker secondary text, readable body/label sizes, mobile step labels and role/speed badges. Baseline/after 28 public/auth/setup/404 pages at desktop and mobile, solid-background text contrast scan found no remaining contrast failures in measured text; images/gradients not covered by scan.
- Profile visibility is a compact Private/Public switch. Public explicitly shares only saved name, username and voluntarily selected completed activities. No social links, profile photo, biography or interview required. Generate a unique username from name plus random suffix only on first explicit publication when missing; preserve chosen existing username and private data. Optional activity picker collapses; Preview/Copy link/View profile context-aware. No native confirm or duplicate Publish/Make private controls; real pending state, success/error toast and safe revocation remain. Existing owned-session checks and 30 activity maximum retained.
- Tests: new missing-username/no-links regression first reproduced 422 then passed; 10 public profile/archive tests pass, 650 fresh responsive states (13 viewports, guest/account/report tabs and synthetic 3-answer interview) with zero geometry/browser errors, 33 final targeted viewport checks plus actual publish/revoke success toasts passed. Before/after screenshots and READABILITY_ACCEPTANCE.json in Downloads/InterviewCrest-Readability-2026-12-27. Physical devices not re-tested. 8777 safely restarted and all existing records/public visibility preserved; home/configure/assets HTTP 200. Release HOLD, no push/deploy, port 8774 untouched.


## 27 Dec original Help Center and owner My Profile
- /help now ports the attached 60,501-byte interviewcrest_help_faq_desktop.html (SHA256 recorded under legacy_reference/stitch-help-faq-2026-12-27). Exact centered masthead, three troubleshooting cards, sticky category/subtopic navigation, 12 accordion questions, search, combined category filtering, live counts, empty/reset state, Expand/Collapse All, accessible hash jumps, responsive collapsible phone topic navigation. Local Tailwind utility output and Lucide sprite; no sample account or external runtime scripts. Corrected source claims to match actual camera/light guidance, speaking budget, reference scoring, optional activity sharing and unavailable self-service deletion/resume features. Real Contact, device, feedback and setup routes connected.
- My Profile now opens dedicated authenticated /profile/me from desktop avatar and mobile dock. Original approved cover/avatar, identity fields and links, actual private photo/cover, bio, headline, location, email, target role, cadence/domain/focus, completed sessions, real reference score ring, comparable trend and available measured observations. Edit Profile connects to Settings. Public preview remains /profile/public-preview; /u/{handle} and preview have restored generic decorative cover + initials + selected metrics, without personal photo, cover, social links, biography or private activity/transcript. Owner view is no-store/noindex, authenticated only. Normal login remains Home; explicit owner-profile intent returns /profile/me. Existing sharing visibility untouched.
- 13 targeted regression tests passed, including owner-only private-data isolation. Two actual Edge QA runs; final 65 viewport states pass (320 to 1920 including portrait/short landscapes and 200% zoom-equivalent), no viewport overflow or browser errors. All 12 FAQ search/filter/reset/expand/hash behaviors and actual desktop navbar Owner My Profile click, public-preview privacy, publish/revoke checked. Screenshots and RESULTS.json in Downloads/InterviewCrest-Help-Profile-2026-12-27. 8777 safely restarted and verified, all 71 users, 85 sessions, 91 guest records, existing 5 shared sessions / 1 published profile preserved. Release HOLD, no deployment or push.


## 27 Dec latest attached profile HTML and ZIPs 6/7
- Profile source: 49,448-byte HTML and latest 49,501-byte HTML (1), both archived byte-exact with SHA256 in legacy_reference/stitch-public-candidate-2026-12-27. Ported the actual source hero, avatar, dark score ring, prep pills and compact focus/completed rows (latest version), observation cards, comparable trajectory, and activity cards. All dynamic sample identities, score numbers, goals, face/voice claims replaced with actual owner data or clearly unmeasured values. Owner route /profile/me displays full private profile; public /u/{handle} and preview use only selected safe fields, neutral cover/initials and selected scores, with no private contacts/media/transcripts. Actual reference-score or weekly completion bars are calculated from completed entries; no fabricated percentages. Original shared nav with active My Profile target.
- ZIP 6: original four source screens and screenshots preserved under legacy_reference/stitch-auth-zip6-2026-12-27. Sign In and Verify Email already matched existing source; Forgot/Reset ported from the new source with real auth endpoints, password reveal, validation, no fake email/timer. Original fonts/icons; all four plus recovery and error states fit 1366x768 without body scrolling, 78 measured layout states and actual synthetic sign-up, OTP, sign-in/home, recovery request/mismatch/invalid reset checks pass. Actual email provider is still simulated.
- ZIP 7: 3 source steps archived in legacy_reference/stitch-account-deletion-zip7-2026-12-27. /account/delete authenticated only; Settings Request account deletion -> actual impact count -> fresh owner-bound 6-digit OTP -> typed DELETE -> verified pending-review SupportRequest receipt. Sensitive permanent erase is NOT enabled; no data is deleted and no sessions are revoked. OTP is visible only for disposable @example.com preview accounts, real accounts cannot receive email until actual verified delivery is configured. Same-origin, per-account and peer limit, expiry, resend cooldown, wrong-purpose/other account/replay handling and atomic request save; all synthetic user/session data preserved. 39 responsive checks and actual wrong-code/valid-code/browser receipt/toast verified; no real account request made. Legal/FAQ reflect pending review. RELEASE HOLD. Full integrated regression and E2E in progress.

### Final integrated local verification (27 Dec)
- Owner My Profile displays latest three completed interview highlights with a link to full history. Public sharing remains independently selected.
- Reference Score Progression now includes Line, Score Bars and Change from Baseline tabs, based strictly on comparable completed reference plans. No fabricated data or private report identifiers in public charts.
- Complete Python regression: 279/279 passed before additive chart changes; focused profile/chart regressions subsequently passed.
- Final integrated browser QA: 771 layout states, 18 functional flows, 76 link checks, zero failures and zero browser errors. Includes drill/quick/full/article voice interviews, authentication, same-session reports, account/profile sharing, helpful and support actions, accessibility/navigation and permission-denial recovery.
- Additional chart QA: 39 responsive states, zero errors, including keyboard tab navigation. ZIP6 authentication and ZIP7 deletion-request states received targeted responsive verification.
- Physical live device verification, real email and permanent transactional account erasure are separate pending release requirements. No production deployment, main push or port 8774 changes. Release HOLD.

### AI, security and camera hardening (27 Dec morning)
- AI: malformed/oversized model responses stop retrying; temporary failures retain bounded recovery. Model-selected coaching uses trusted reference evidence and server-authored actions. Unrelated answers and question echoes use clarifying probes. Adaptive questions without independently checkable rubrics remain unscored and report partial reference coverage. Historical records unchanged. Synthetic Qwen 2.5 1.5B review completed in 13.25s with exact transcript evidence and unchanged reference score; no semantic calibration claim.
- Security: generic no-store validation errors redact rejected transcript input; password change/reset invalidate pending account-deletion OTP; invalid zero-port/duplicate Origin rejected. Ownership, public-profile allowlist, OTP attempts, rate limits and body limits verified. Fifty targeted tests passed; no exhaustive independent penetration test or production audit.
- Camera: four cosmetic local looks (Original/Natural/Soft Light/Warm) carry from Configure to the same live session in sessionStorage, no room filter controls. Soft Light CSS brightness 1.22, contrast .90; browser synthetic gray rendered 110 -> 134. Live head-and-shoulder guide, lighting and coarse recent raw-frame scene movement, without identifying faces, recording media or altering score. Private owned report shows per-answer observed scene movement only when available; no facial-expression, gaze, emotion or posture inference. No DB migration.
- Final verification: 292 Python tests, 8 JavaScript fixture files, 305 responsive browser states, 19 workflows, 76 links and zero browser errors/failures. 1/5/15-minute and article interview, filter carry-over, private visual observations, auth/report ownership verified with fake devices and synthetic answers. Camera filter mobile/desktop captured; physical appearance trial remains owner-side. Preview 8777 updated with existing data and visibility preserved; 8774 untouched. Production, real email, distributed rate limits, TiDB rehearsal and independent score calibration remain HOLD.

### Approved motion and hero background (27 Dec)
- Inspired by Magic UI animated grid, Motion scroll-triggered reveal and Motion Primitives selected-state motion. Implemented with original local CSS and vanilla JavaScript; no React migration, third-party dependencies, network assets or copy/layout changes.
- Landing hero has a subtle cobalt grid with seven slow accent cells; grid animates only while visible and pauses when hidden. Public content enters once with restrained 520ms opacity/10px transform, remains readable before animation, never forces scroll or animates live interview controls. Reduced-motion preference disables decorative motion.
- Navigation/tab active marker follows actual aria-current/aria-selected; selected interview mode and focus retain cobalt side accent without swapping border width or shifting card geometry. Marker is non-interactive, no overflow or duplicate nodes on navigation; mobile report scrolling remains unhindered.
- Shared assets ic-motion-polish.css/js on 15 active shells. QA script scripts/qa_motion_polish.py: 108 responsive states, real selection, scrolling, grid pause, reduced motion, stable mode-card geometry and no browser errors. Integrated disposable browser QA: 305 layout states, 19 flows, 76 link checks, zero failures/errors, including 11 report categories and all 1/5/15-minute and article interviews.
- Preview 8777 returns HTTP 200 for home, configure, features, login and both latest motion assets; no restart or data change needed. Release HOLD. See Downloads/InterviewCrest-Motion-Polish-2026-12-27 and InterviewCrest-Motion-Integrated-2026-12-27 for synthetic evidence.

### Clean repository preparation (27 Dec)
- Active modular source folders preserved. Removed 38 confirmed redundant/superseded files (11 templates, 27 static assets); exact original rollback copies in ignored local archive. Retained actual active routes, libraries, font licenses and dynamically addressed topic pages. Raw Stitch design exports excluded from Git except two curated scoring-generator inputs.
- Portable README, CONTRIBUTING.md, repository structure guide, local dependency constraints, line-ending rules, VS Code nesting and source-candidate checker added/updated. Candidate: 657 files (about 6.4 MiB versus 11.2 MiB pre-cleanup). Pattern scan/whitespace/compile checks passed; clean pruned snapshot 292 Python tests, eight JS fixtures and 108 browser states passed. 8777 home and configure HTTP 200. Existing main commit d3b1f80 and Git index unchanged; RELEASE HOLD.
