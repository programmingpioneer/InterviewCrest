"""Explicit staging product composition. No module-level server or deployment.

The caller supplies a verified/migrated factory, dedicated mailer, provider,
persistent secret and recipient allowlist. This module does not read secrets,
run migrations, send mail at import, or lift the production release HOLD.
"""
from fastapi import Request
from fastapi.responses import JSONResponse
from app.core.shared_rate_limit import SharedRateLimiter
from app.staging_auth import build_staging_auth

def build_staging_product(factory,secret,base_url,mailer,allowed_recipients,*,google_provider,guest_agents,start_worker=False,media_store=None,allow_local_staging_workspace=False,open_registration=False):
    if google_provider is None:
        raise ValueError("Explicit Google provider required for staging product")
    app=build_staging_auth(factory,secret,base_url,mailer,allowed_recipients,
        start_worker=start_worker,google_provider=google_provider,allow_local_staging_workspace=allow_local_staging_workspace,open_registration=open_registration)
    app.state.adaptive_fixture_enabled=False
    # Limit all product mutations before finer-grained route budget keys.
    if media_store is not None:
        from app.modules.auth.workspace_media import WorkspaceMedia
        app.state.workspace_media=WorkspaceMedia(factory,media_store,secret)
        app.state.media_cleanup_tick=app.state.workspace_media.cleanup
    media_limit=SharedRateLimiter(factory,secret,"staging-media-upload")
    app.state.workspace_media_limiter=media_limit
    global_limit=SharedRateLimiter(factory,secret,"staging-product-global")
    peer_limit=SharedRateLimiter(factory,secret,"staging-product-peer")
    app.state.interview_create_limiter=SharedRateLimiter(factory,secret,"staging-interview-create")
    app.state.learning_state_limiter=SharedRateLimiter(factory,secret,"staging-learning-state")
    guest_limit=SharedRateLimiter(factory,secret,"staging-guest-create")
    app.state.staging_extra_limiters=[global_limit,peer_limit,app.state.interview_create_limiter,app.state.learning_state_limiter,guest_limit,media_limit]

    def product_write_guard(request:Request):
        path=request.url.path
        if request.method not in {"GET","HEAD","OPTIONS"} and path.startswith("/api/v1/"):
            # R2-backed uploads must be wired and verified before enabling them.
            # No silent fallback to uploading private media to the staging database.
            if path in {"/api/v1/auth/workspace-image/avatar","/api/v1/auth/workspace-image/cover"} and media_store is None:
                return JSONResponse({"detail":"Image uploads are temporarily unavailable."},status_code=503,headers={"Cache-Control":"no-store"})
            if path in {"/api/v1/auth/workspace-image/avatar","/api/v1/auth/workspace-image/cover"} and request.method=="POST" and not media_limit.allow("all-upload-attempts",20,86400):
                return JSONResponse({"detail":"Staging image upload budget reached."},status_code=429,headers={"Cache-Control":"no-store","Retry-After":"86400"})
            peer=request.client.host if request.client else "unknown"
            if not global_limit.allow("all-product-writes",1200,3600) or not peer_limit.allow(peer,240,3600):
                return JSONResponse({"detail":"Too many requests"},status_code=429,headers={"Cache-Control":"no-store","Retry-After":"3600"})
        return None
    app.state.staging_product_write_guard=product_write_guard

    from app.api.v1.router import router as health_router
    from app.modules.auth.account_router import router as account_router
    from app.modules.auth.workspace_router import router as workspace_router
    from app.modules.auth.sharing_router import router as sharing_router,public_router
    from app.modules.interviews.router import router as interview_router
    from app.modules.evaluation.router import router as evaluation_router
    from app.modules.interviews.adaptive_router import router as adaptive_router
    from app.modules.learning.state_router import router as learning_state_router
    from app.modules.learning.article_helpful import router as helpful_router
    from app.modules.support.router import router as support_router
    app.include_router(health_router)
    for router in (account_router,workspace_router,sharing_router,interview_router,evaluation_router,adaptive_router,learning_state_router,helpful_router,support_router):
        app.include_router(router,prefix="/api/v1")
    app.include_router(public_router)
    from app.connected_web import register_connected_pages
    from app.modules.interviews.guest_routes import register_guest
    return register_connected_pages(app,guest_registration=lambda a:register_guest(a,guest_agents=guest_agents,guest_start_limiter=guest_limit))
