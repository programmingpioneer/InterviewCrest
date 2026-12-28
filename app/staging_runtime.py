"""Explicit dedicated staging composition, never a production entry point.
No environment secrets are loaded from files and no connections occur on import.
"""
from dataclasses import dataclass, field
import logging
import os
import re
from sqlalchemy import select, text
from fastapi.responses import JSONResponse
from email_validator import validate_email
from app.core.staging import load_staging_settings, _required
from app.core.staging_db import prepare_runtime_engine, verify_staging_database, hosted_target
from app.db.session import build_session_factory
from app.db.models import Category
from app.integrations.staging_mail import BrevoStagingMailer
from app.integrations.staging_media import StagingMediaStore
from app.integrations.google_oidc import GoogleOIDC
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.staging_product import build_staging_product

class RuntimeConfigError(RuntimeError):
    pass

@dataclass(repr=False)
class Runtime:
    config: object
    engine: object
    factory: object
    mailer: object
    media: object
    google: object
    recipients: tuple
    s3: object
    open_registration: bool=False
    db_target: object=None
    r2_bucket: str=''
    def close(self):
        self.s3.close()
        self.engine.dispose()

def prepare_runtime(env):
    """Validate and construct actual provider adapters lazily.
    Explicit keys prevent fallback to another app's default credential chain.
    """
    engine=s3=None
    try:
        config=load_staging_settings(env)
        target=hosted_target(env)
        expected_sender=validate_email(_required(env,"IC_STAGING_EMAIL_FROM"),check_deliverability=False).normalized
        if config.sender.casefold()!=expected_sender.casefold():raise ValueError("Dedicated staging sender required")
        endpoint=_required(env,"IC_R2_ENDPOINT")
        bucket=_required(env,"IC_R2_BUCKET")
        if not re.fullmatch(r"https://[0-9a-f]{32}\.r2\.cloudflarestorage\.com",endpoint) or not re.fullmatch(r"interviewcrest-staging-media(?:-[a-z0-9]+)*",bucket):
            raise ValueError("Dedicated private staging media configuration required")
        redirect=_required(env,"IC_GOOGLE_REDIRECT_URI")
        if redirect!=config.settings.base_url+"/api/v1/auth/google/callback":raise ValueError("Exact staging OAuth callback required")
        mode=env.get("IC_STAGING_OPEN_REGISTRATION","false")
        if mode not in ("true","false"):raise ValueError("Invalid registration mode")
        open_registration=mode=="true"
        if open_registration:
            if env.get("IC_STAGING_ALLOWED_RECIPIENTS",""):raise ValueError("Conflicting recipient policies")
            recipients=()
        else:
            allowed=_required(env,"IC_STAGING_ALLOWED_RECIPIENTS")
            recipients=tuple(dict.fromkeys(validate_email(v.strip(),check_deliverability=False).normalized.casefold()
                for v in allowed.split(",")))
            if not 1<=len(recipients)<=5:raise ValueError("One to five approved staging recipients required")
        access=_required(env,"IC_R2_ACCESS_KEY_ID")
        secret=_required(env,"IC_R2_SECRET_ACCESS_KEY")
        google=GoogleOIDC(_required(env,"IC_GOOGLE_CLIENT_ID"),_required(env,"IC_GOOGLE_CLIENT_SECRET"),config.settings.base_url)
        engine=prepare_runtime_engine(config.settings.database_url,config.ca_file,target)
        mailer=BrevoStagingMailer(config.brevo_key,config.sender,config.settings.base_url,recipients,open_registration=open_registration)
        import boto3
        from botocore.config import Config
        s3=boto3.client("s3",endpoint_url=endpoint,region_name="auto",
            aws_access_key_id=access,aws_secret_access_key=secret,verify=True,
            config=Config(signature_version="s3v4",connect_timeout=10,read_timeout=15,
                retries={"max_attempts":1,"mode":"standard"},s3={"addressing_style":"path"},
                request_checksum_calculation="when_required",response_checksum_validation="when_required"))
        media=StagingMediaStore(s3,bucket)
        return Runtime(config,engine,build_session_factory(engine),mailer,media,google,recipients,s3,open_registration,target,bucket)
    except Exception:
        if s3 is not None:s3.close()
        if engine is not None:engine.dispose()
        raise RuntimeConfigError("Staging configuration unavailable; check the dedicated provider settings.") from None

def verify_runtime(runtime):
    """Read-only real connection, schema and R2 bucket checks; no email or DDL."""
    try:
        result=verify_staging_database(runtime.engine,runtime.db_target)
        with runtime.factory() as db:
            roles=set(db.scalars(select(Category.slug)).all())
            if not set(GUEST_ROLE_NAMES)<=roles:
                raise RuntimeConfigError("Staging role catalog missing; explicit seed required")
        runtime.s3.head_bucket(Bucket=runtime.r2_bucket)
        return result
    except RuntimeConfigError:
        raise
    except Exception:
        raise RuntimeConfigError("Staging database or private media verification failed.") from None

def create_app():
    """Authorized staging only; no automatic migration, seeding or production mode."""
    if os.environ.get("IC_ENABLE_STAGING_RUNTIME")!="approved-staging-only":
        raise RuntimeConfigError("Explicit staging runtime gate required; release HOLD")
    runtime=prepare_runtime(os.environ)
    try:
        verify_runtime(runtime)
        from app.integrations.guest_agents import configured_agents,build_cloud_quota
        agents=configured_agents(quota=build_cloud_quota(runtime.factory,runtime.config.otp_secret),hosted=True) if os.environ.get("IC_LLM_PROVIDER") else None
        app=build_staging_product(runtime.factory,runtime.config.otp_secret,runtime.config.settings.base_url,
            runtime.mailer,runtime.recipients,google_provider=runtime.google,guest_agents=agents,
            start_worker=True,media_store=runtime.media,open_registration=runtime.open_registration)
        from app.integrations.groq_voice import configure_voice
        app.state.cloud_voice_provider=configure_voice(runtime.factory,runtime.config.otp_secret,hosted=True)
        # Fixed capability names only, never configuration values or provider diagnostics.
        logging.getLogger("uvicorn.error").info("InterviewCrest staging startup: cloud_llm=%s hosted_voice=%s",
            "groq" if agents is not None else "off", "groq" if app.state.cloud_voice_provider is not None else "off")
        # Hosted speech is explicitly gated and disabled by default; AI remains optional.
        # Readiness remains database-only; reference practice stays available.
        @app.get("/readyz",include_in_schema=False)
        def ready():
            try:
                with runtime.engine.connect() as db:db.execute(text("SELECT 1"))
                return {"status":"ready","database":True}
            except Exception:
                return JSONResponse({"status":"unavailable"},status_code=503,
                    headers={"Cache-Control":"no-store"})
        from contextlib import asynccontextmanager
        previous=app.router.lifespan_context
        @asynccontextmanager
        async def lifespan(application):
            try:
                async with previous(application):yield
            finally:runtime.close()
        app.router.lifespan_context=lifespan
        return app
    except RuntimeConfigError:
        runtime.close()
        raise
    except Exception:
        # Dependency exceptions can include credential-bearing connection details.
        # Suppress the original traceback at the hosted factory boundary.
        try:runtime.close()
        except Exception:pass
        raise RuntimeConfigError("Staging runtime initialization failed; check the dedicated settings.") from None
