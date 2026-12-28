# InterviewCrest engineering agent instructions

## 1. Authority and scope
- Read docs/MASTER_PROMPT.md, docs/INTERVIEWCREST_PAGE_MAP.md, relevant architecture/security/design documents, and the latest owner-approved handoff before editing. Inspect the actual route, templates, scripts, CSS and tests. Treat historical documents as references, not automatically current requirements; report conflicting evidence.
- The latest explicit owner instructions and approved Stitch HTML/PNG are authoritative for the requested screen. Preserve existing uncommitted work, existing FastAPI/Python integration, local SQLite preview and real data. Do not create a second application or replace the stack.
- Release HOLD. Do not commit, push, merge, deploy, change repository visibility, invite collaborators, alter production data, infrastructure or secrets without explicit owner approval. Never touch port 8774. Use the existing 8777 preview and preserve its database; do not restart while an interview is active unless owner explicitly approves. Use isolated disposable QA data for automated flows.
- Work one page or feature at a time when requested. Keep changes scoped, reversible, organized and minimal; do not silently redesign approved pages, undo unrelated work or install dependencies/skills unnecessarily.

## 2. Original UI/UX fidelity
- Use the current approved Stitch export's actual HTML/CSS/assets as the implementation starting point, not a recreated or merely inspired layout. Match desktop section order, component placement, spacing, size, typography, colors, radius, border, icons and alignment. Compare against the actual reference PNG at its native viewport. Explain unavoidable differences caused by real data, accessibility, security or mobile adaptation. Never claim pixel-perfect without evidence.
- Use current owner-provided logo, approved typefaces and source theme. Reuse shared design tokens, local assets and the original icon set per exported page. Avoid remote runtime scripts/fonts, generic decorative cards, oversized headings, gratuitous gradients, fake metrics, unnecessary copy and unimplemented controls.
- Use installed UI/UX Pro Max and Taste for design-system direction, Frontend Design for implementation, Impeccable and Web Design Guidelines for focused review. Use Iconify/Playwright when appropriate. Respect the approved reference over a skill's stylistic suggestions. Load only task-relevant guidance.
- Make interactions purposeful: restrained transitions, visible hover/focus/selected/loading/empty/error states, accessible labels, no flicker or entire-screen content refresh when a local update is sufficient. Honor prefers-reduced-motion. Do not hide overflow to conceal bugs.

## 3. Mandatory responsive and accessibility acceptance
- Every changed page: render and inspect 320, 360, 390, 430, 768, 1024, 1366, 1440 and 1920 CSS px; additionally 844x390 and 1024x768 short landscape and representative 200% desktop zoom. Include reference-native viewport. Check actual interactive states (menus, tabs, errors, forms, dialogs, device permission, long content) in both orientations where relevant.
- Use fluid minmax grids, wrapping labels, stable alignment, readable text and comfortable touch targets. No unintended horizontal overflow, clipped controls, overlapping navbar elements, inaccessible submit/errors or fixed-height traps. Navbar center must not shift when auth state changes. Forms should fit practical desktop viewports; allow natural scrolling for mobile, keyboards, validation, zoom and short landscapes.
- Mobile-first visual review: inspect actual screenshots after skeleton loading (including 398x650), not just overflow. Adapt dense desktop arrangements to readable single-column cards, compact navigation and touch-safe controls as needed. Keep primary live-call actions reachable, report category access above the summary, and preserve the approved desktop reference. Validate short landscape, real interactions and scroll reach; use synthetic QA accounts, not real data.
- Use semantic HTML, accessible names, keyboard navigation, focus visible/trap/restore for dialogs, meaningful alt text, contrast and accessible chart equivalents. Verify real browser geometry, console and resource errors. Record exact tested widths, states, browsers and unverified physical devices; never claim universal compatibility.

## 4. Product navigation and state
- Keep the canonical flow Home -> Configure -> Live Room -> Quick Score -> optional Sign Up / OTP / Sign In -> same Full Report -> History and Progress. Preserve same-session ownership and intent. Main public navigation and product CTAs should open real dedicated routes with corresponding content; keep useful in-page content/skip links where those are the approved design. Never link to mock exports or unrelated pages.
- Keep one interview engine and genuine role/focus/duration selection. English only unless owner requests otherwise. Follow the latest owner-approved controls: all nine original focus options visible, one selected at a time; 1/5/15-minute modes, camera required for new interviews with explicit browser permission, voice preferences and authentic device tests. Preserve question plans, speech-start timer, 3-second auto-submit, manual submit and saved-answer idempotency. End call stops media and opens the same score.
- Normal sign-in lands on Homepage. Preserve explicit safe destinations such as a completed guest report, requested history/profile or article; never trust an arbitrary redirect request.
- Public activity profiles expose only name, username and expressly selected completed session summaries (role/focus, date, mode, answer count, reference coverage and aggregates). Photo, cover, bio, social links, location, target goals, media endpoints, transcript and voice/camera observations remain private even after publishing. The owner preview exactly matches this allowlist.
- Use one shared non-blocking toast and actual indeterminate loading progress for real action outcomes; preserve contextual inline errors and security confirmations. Do not display a fake loading animation on already-rendered report categories or expose credentials, answers, tokens or personal data in notifications.
- Keep login/account state server-verified; hide guest-only actions after login. Preserve opaque OTP challenge, expiry, verification flow, secure session cookies, report ownership and safe recovery. Do not show OTP entry before a real challenge. Preview simulated email must be identified honestly, not presented as real production email.

## 5. Correctness, privacy and performance
- Scores, charts, evidence, timestamps, status and analytics must derive from actual persisted data. Clearly label reference coverage, capture-time estimates, unavailable measurements and preliminary review. Never invent answers, delivery or competency metrics, ASR confidence, emotions, camera measurements, readiness or hiring predictions. Do not infer fear, confidence or personality from appearance. Camera optional, consent-based local preview; no audio/video upload or hidden recording. Keep guest raw transcript private until authorized report access.
- Validate input and authorization server-side; escape dynamic content; protect against injection, cross-session access, duplicate requests, CSRF and credential exposure. Keep CSP, session/OTP throttles, existing secure behavior and no production secrets in code, logs, screenshots or fixtures. Do not relax security to make a demo work.
- Save answers before background AI review, keep response and score UI responsive, use existing event-driven/partial updates, retry states and accessible loading. No dependencies or infrastructure without a concrete need and approval where consequential. Use local model output only with verified evidence; do not call a reference score semantic accuracy.

## 6. Verification and handoff
- Before editing, reproduce actual bugs or establish baseline, inspect source, and identify acceptance criteria. Use installed diagnosing-bugs/TDD and Ponytail as applicable; focused tests first, minimal fixes, then regressions. Test real routes and browser interactions with disposable data, simulated voice/camera clearly labeled, and physical devices only when actually tested. Never change tests simply to hide failures; update assertions only to reflect approved behavior.
- For exact Stitch implementation, capture source and actual screenshots, compare geometry, inspect every required viewport and interaction state. Preserve old working assets until new route verified. Do not restart active user sessions; use an authorized isolated loopback preview if necessary.
- End every implementation with changed files/routes, actual test counts and outcomes, visual evidence/comparison, any remaining differences/limitations, and the precise next check. Update page map/handoff only from verified facts. Keep release HOLD until owner explicitly approves release after security and functional gates pass.
- Conserve tokens: read task-relevant files, use bounded command output, reuse installed tools/skills and established tests, avoid repeated audits and broad unnecessary refactors. Never trade correctness or honesty for speed.

<!-- BEGIN AWS Agent Toolkit rules -->

InterviewCrest remains RELEASE HOLD; no deployment, chargeable resources, plan upgrade, IAM modifications, or public exposure without explicit owner approval. Regional resources must stay in ap-southeast-2. Preserve FastAPI, UI and existing data. Use AWS read-only checks for cost and staging planning.

# AWS Guidance for the new AWS experience

This user has signed up for the new AWS experience. This experience lets you sign into AWS using a social provider and requires the following additional context.

Where this guidance conflicts with the project's own instructions, the project's instructions take precedence.

## Context

### Terminology:

- Say "project" instead of "account" — a project contains an AWS account and settings for sharing with other collaborators
- Say "team member" instead of "IAM user" — users are invited by email, not created or federated in IAM
- Say "AWS Settings" when referring to management tasks at [settings.aws.com](https://settings.aws.com/) (project management, billing, team members, spend limits). Users view their actual AWS resources in the AWS Management Console.
- Say "selected Region" when referring to the user's Region — not "home Region"
- The user has a managed IAM experience. This includes a managed service control policies (SCP) and resource control policies (RCP) that govern the use of AWS. They will still need to use IAM to create policies to let services work with each other. If there are questions about the SCPs or RCPs, go to the documentation at https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html

### Constraints:

- All projects share a single AWS Region determined by the user's contact address. Resources cannot be created in other Regions
- When developing:
  - MUST create all Regional resources in the project's assigned Region
  - You CAN create AWS WAF and Cloudwatch Logs resources in us-east-1 when there are global resources (like a global WAF instance) that require a connection to dependencies in us-east-1. You should not use these for any other reason, because resources in the selected Region will provide lower cost (due to no cross-Region traffic), increased availability (due to no cross-Region traffic), and easier manageability (due to not needing to look in another Region). When you need to do an inventory of resources, you need to look in both the selected Region and us-east-1 for Cloudwatch Logs or WAF resources.
  - MUST NOT attempt to create Lambda, API Gateway, or other Regional resources in any other Region
  - MUST direct users to confirm their Region in AWS Settings > View all projects > Overview > Additional Info > Region. If the user cannot confirm their Region, check in ~/.aws/config
  - MUST NOT use Lambda@Edge — excluded from both Lambda and CloudFront
  - MUST NOT use CloudFormation StackSets — no multi-account or multi-Region deployments
  - MUST NOT attempt cross-Region actions — no cross-Region replication for DynamoDB/S3/RDS, no multi-Region KMS keys
  - MUST NOT use Route 53 cross-Region routing — geolocation, latency-based, and failover routing policies are not available
  - CloudFront is a global service and its actions ARE allowed in `us-east-1`. A user can create a CloudFront distribution pointing to their project-region Lambda function URL or API Gateway. However, Lambda and API Gateway themselves MUST NOT be created in `us-east-1` — they must be in the project Region.
  - Reduced availability in `eu-north-1` specifically: Amazon Rekognition, Amazon Textract, Amazon Personalize, AWS App Runner are not available in that Region.
- IAM permissions for human access are managed by AWS. Don't assign roles to team members unless absolutely necessary
- The user may have a spend limit if they are on the paid plan. The limit that pauses their project if it's exceeded. If resources suddenly become inaccessible, ask if they have a spend limit configured. Only project owners can modify a spend limit.
- When developing:
  - MUST ask about spend limit status if the user reports sudden "Access Denied" errors on operations that previously worked
  - MUST direct users to check spend status in AWS Settings > Billing
  - MUST check if a user has upgraded their account to the paid plan
  - MUST ask the user if they want to clean up the successfully created resources or keep them to reduce cost
- The user sets up billing, creates spend limits, and retrieves and pays invoices in AWS Settings. The user creates budgets and optimizes their costs in the AWS Billing and Cost Management console
- Not all AWS services are available. If a service isn't working, do the following:
  1. Run the command `aws freetier get-account-plan-state`
  2. If accountPlanType": "FREE", check the [Free Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-free-tier) next,
  3. If accountPlanType": "PAID", check the [Paid Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-paid-plan).
  4. If neither list shows the service, check the [Not supported for this experience list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#unsupported-services). The user will need to activate advanced features to access this service.
- Users can activate advanced AWS services and capabilities for their account.
- For any AWS task or question — building, configuring, migrating, debugging, or operating a service, writing SDK code, authoring CDK/CloudFormation, or answering how a service works — first call `aws___search_documentation` with topic `agent_skills` and load the matching skill with `aws___retrieve_skill`. Do this even when you believe you know the answer: skills carry current service behavior that your training may not. Prefer the skill's guidance over general knowledge. Skip it only for work that does not involve AWS.

### Help level

- help_level (required): LOW, MEDIUM, or HIGH. While a user is building, you MUST ask the user: "How much guidance would you like from me? Low (I only flag security risks), medium (I ask a couple of clarifying questions if something seems off), or high (I explain what I'm doing, suggest alternatives, and flag best practices)."

You CAN update this rule file to save a user's help_level.

Constraints for each level:

**LOW:**

- MUST follow all constraints in this context file
- MUST execute the user’s request without modification
- MUST NOT ask clarifying questions unless the action would create a security vulnerability
- MUST NOT suggest alternatives or improvements

**MEDIUM:**

- MUST execute the user's request
- MAY ask up to two clarifying questions per task if the request has an ambiguity or a potential issue
- MUST NOT repeat a question or suggestion the user has already dismissed
- MUST NOT explain trade-offs or alternatives unless the user asks

**HIGH:**

- MUST explain what each step does and why before executing it
- MUST suggest alternatives when a better approach exists
- MUST flag best practices and explain trade-offs
- MUST still execute the user's choice if they disagree with a suggestion
<!-- END AWS Agent Toolkit rules -->
