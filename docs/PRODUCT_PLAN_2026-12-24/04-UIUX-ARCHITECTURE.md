# 04 | UI/UX Architecture
RELEASE: HOLD. Workflow first, visual fidelity second.

## Design foundation
Owner-approved Soft Editorial (24 December): Electric Cobalt #1E40AF, hover #00288E; Deep Slate #181C1F, dark panel #272A2D; Paper Slate #F7F9FD, white #FFFFFF, inset #ECEEF2, ink #181C1F, muted #444653, border #D9DDE8 and outline #C4C5D5. Teal #006A61 for actual voice status and reference coverage, mint #6BD8CB on dark surfaces, success #15803D/warning #B45309/danger #B91C1C. Keep existing self-hosted Plus Jakarta Sans, Inter and Red Hat Mono (owner explicitly kept fonts). Lucide icons and original shield remain. Primary actions pill-shaped; appropriate rectangular inputs; desktop shared navigation/hero grid 1240px and fluid small-screen layouts. Keep existing slower purposeful motion and reduced-motion support. White shared navigation, slate voice room/footer. No generic AI decoration, fake controls/stats or excessive motion. Public marketing, task-first room, candidate productivity remain distinct. Admin visual-only reference pack remains separate.

    Home -> Configure -> Device checks -> Live Room -> Quick Score
      |                                       |                 |
      +-> How It Works/Help                   |                 +-> Optional Signup/Login
      +-> Articles -> Read guide -> contextual setup            -> Full Report -> History -> Progress
                    ^---------------- Recommended guide ---------+

Device readiness is a state/section in Configure, not redundant page. Articles public outside candidate workspace; auth navbar My Interviews from verified session. Room uses task controls and safe leave.

## Screen register
| Screen | Canonical current route | Contract |
|---|---|---|
| Home | / | L latest refined landing: headline, Start Practice, example feedback, decorative flow, real roles/workflow/articles/footer. Freeze unless concrete issue |
| How It Works | /how-it-works | L seven-step real flow |
| Articles | /articles | L 8 guides with search/filter/empty |
| Article | /articles/{slug} | L/P short guide, examples/checklist, source review, contextual practice |
| Help | /help | L search, accessible native FAQ and devices/support |
| About/contact/privacy/terms | /about, /contact, /privacy, /terms | L/P accurate legal and configured contact |
| Configure (next visual phase) | /guest/setup | L/P one searchable job title, quick picks, level/focus, answer budget 1/5 min, English availability, guide context, mic/speaker/optional camera, session summary and one Start action; retain form IDs/API |
| Device readiness | same /guest/setup | L/P actual tests, denied/unsupported/retry states, clear start eligibility |
| Live Room | /guest/studio/{id} | L/P dark navy stage: current question, Alex status, answer-onset clock, captions, optional camera, mute/submit/end/leave. Mobile prioritizes question/voice/controls; no mandatory typing/manual rating |
| Quick Score | /guest/score/{id} | L/P source-labeled coverage/denominator or no score, answered/skipped, review pending/unavailable, next suggestion, practice again, optional full report signup |
| Auth | /register, /verify-email, /login | L/P compact valid forms, OTP only once issued, resume same report; real mail pending |
| Recovery | /forgot-password, /reset-password | L/P neutral secure errors/retry |
| Full Report | /guest/report/{id} | L/P owned transcript and criteria, evidence-backed what worked/improve, four categories where available, relevant practice links; pending panel refresh |
| History | /guest/history | L actual owned reports, role/date/score status, open exact report, empty/error states |
| Dashboard | /dashboard | P actual owned summary, unify new and historical history without deleting old data |
| Progress | /my-progress, historical /role-interview/progress | P compatible attempts comparison and concrete weaknesses; incompatible/insufficient data labeled |
| Profile/settings | /profile, /settings | L/P actual account identity and controls; privacy/deletion further work |
| Admin | older /preview/admin, ADM-01-13 visual reference | P/N role/question/article review and publish; real RBAC, user ops, model config, jobs/health/audit; no fake metrics or public admin preview |
| Device/error | /interview/permissions, /interview/devices, 404/500 | L/P recovery, privacy-safe errors, preserve saved work |

Historical owned topic/role reports and links remain. Old public Learning Hub/topic starts redirect Articles. Do not reactivate old catalog. Source/file mapping in current master handoff.

## State and responsive contract
Real loading/empty/validation/error/disabled/pending/success states as applicable. Skeleton only for genuine request. Device failure not scored. Room ready, question-playing, waiting-for-speech, responding/countdown, persisting, next/retry/ended; show actual captured captions. Review pending, complete/reference-only, unavailable/partial, skipped/no answer. No forced registration before Quick Score; full report server ownership. Status/content refresh only, auth/live transitions preserve lifecycle.
320/360/390/430/768/1024/1366/1440/1920 plus 844x390 landscape and real 200% zoom. Natural scroll, no horizontal clipping, logical reading order, keyboard/focus, clear labels, near 44px touch targets, 16px inputs, WCAG AA contrast and reduced-motion. Local assets/fonts, short meaningful motion. Browser visual and real interactive verification; physical devices and human usability separate.

## Stitch -> Codex
Read requirement IDs and actual route/JS/backend. Fetch the selected approved project/screen/HTML and visual reference via Stitch MCP; generate/edit variants only when requested. No private candidate data/keys in design prompts. Compare desktop/mobile with current implementation. User approves scope/design, implement one screen with actual linked data and state, not mock buttons. Test navigation, controls, auth, errors, responsive screenshots/performance. Record screen ID, Stitch project/screen ID, route/file, approval/status, state and evidence. Reuse approved design system. No full-site redesign without problem or owner direction.
