# API contract draft
Versioned /api/v1 routes for auth, profile, interviews, turns, evaluation, guides and admin. Explicit request/response schemas; 401/403/404/409/422/429/503 as appropriate. Idempotency on session completion. Ownership enforced server-side. Final OpenAPI contract to be generated and tested during implementation.

A11 read-only GET /api/v1/learning-hub/categories returns planned_directory status with static approved category metadata; not published DB question content. Public directory /learning-hub and known slug overview; unknown slug 404. No write endpoint or progress persistence.

A12.2 GET /api/v1/learning-hub/categories/{slug}/topics returns planned_taxonomy and nested static topic metadata. GET /learning-hub/{slug}/{topic_slug} returns a planned topic roadmap; unknown or cross-category slug 404. No public mutations or unpublished database content.

A13.3 GET /api/v1/learning-hub/categories/{slug}/topics/{topic_slug}/questions: optional difficulty beginner/intermediate/advanced, limit 1..10 default 5, after 0..2147483647 default 0. Returns category/topic, status available/unmapped, items (current reviewed revision and source metadata), next_after nullable. 404 unknown planned identity, 422 invalid input, 503 disconnected or invalid mapped/reviewed data. Cache-Control no-store; no write route. Current-state pagination only.

A14.2.1 local authenticated /api/v1/learning-state: GET /questions?ids=1&ids=2 (1..10 IDs), PUT /questions/{qid}/saved and /studied with strict {enabled:boolean,version:positive integer}; GET /saved (after,limit 1..10), GET /progress/{category}/{topic} returns current published and matching studied counts. Owner from session; no user_id input. Positive changes require current publication and mapped topic; stale 409, unavailable 404, unauthorized 401/403, invalid 422, write limit 429, generic database failure 503. No-store through local middleware. Removal may work after withdrawal.

## P06-A14.2.2 personal learning workspace
GET /api/v1/learning-state/progress returns items with category, category_name, topic, title, published and studied for mapped topics with current publications. Session owner only. Reuses topic counting rules.
