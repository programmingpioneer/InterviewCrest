"""Factory composition without real provider credentials or connections."""
import unittest
from unittest.mock import patch
from pathlib import Path
import certifi
from secrets import token_hex, token_urlsafe
from sqlalchemy.engine import URL
from app.core.staging_db import STAGING_HOST,STAGING_RUNTIME_USER

class StagingRuntimeTests(unittest.TestCase):
    def env(self):
        return {"IC_ENV":"staging","IC_BASE_URL":"https://stage.example.com",
            "IC_SECRET_KEY":token_hex(32),
            "IC_DATABASE_URL":f"mysql+pymysql://{STAGING_RUNTIME_USER}:{token_urlsafe(24)}@{STAGING_HOST}:4000/interviewcrest_staging",
            "IC_DATABASE_CA_FILE":certifi.where(),"IC_BREVO_API_KEY":token_urlsafe(24),
            "IC_STAGING_DB_HOST":STAGING_HOST,"IC_STAGING_DB_PORT":"4000","IC_STAGING_DB_NAME":"interviewcrest_staging","IC_STAGING_DB_USER":STAGING_RUNTIME_USER,
            "IC_R2_ENDPOINT":"https://"+("a"*32)+".r2.cloudflarestorage.com","IC_R2_BUCKET":"interviewcrest-staging-media",
            "IC_STAGING_EMAIL_FROM":"interviewcrest@programmingpioneer.com",
            "IC_GOOGLE_REDIRECT_URI":"https://stage.example.com/api/v1/auth/google/callback",
            "IC_EMAIL_FROM":"interviewcrest@programmingpioneer.com",
            "IC_STAGING_ALLOWED_RECIPIENTS":"candidate@example.com",
            "IC_R2_ACCESS_KEY_ID":token_urlsafe(24),"IC_R2_SECRET_ACCESS_KEY":token_urlsafe(32),
            "IC_GOOGLE_CLIENT_ID":"fixture.apps.googleusercontent.com",
            "IC_GOOGLE_CLIENT_SECRET":token_urlsafe(24)}
    def test_runtime_builds_real_adapters_without_network(self):
        from app.staging_runtime import prepare_runtime
        with patch("boto3.client") as s3:
            runtime=prepare_runtime(self.env())
            self.addCleanup(runtime.close)
            self.assertEqual(runtime.media._bucket,"interviewcrest-staging-media")
            self.assertEqual(runtime.google.redirect_uri,"https://stage.example.com/api/v1/auth/google/callback")
            self.assertEqual(runtime.recipients,("candidate@example.com",))
            self.assertNotIn("fixture-secret",repr(runtime))
            self.assertEqual(s3.call_args.kwargs["endpoint_url"],"https://"+("a"*32)+".r2.cloudflarestorage.com")
            self.assertFalse(runtime.engine.pool.checkedout())
    def test_invalid_scope_and_missing_secrets_fail_before_client_creation(self):
        from app.staging_runtime import prepare_runtime,RuntimeConfigError
        for key,value in [("IC_ENV","production"),("IC_DATABASE_URL","mysql+pymysql://root:fixture@wrong.example:4000/docodive"),
            ("IC_EMAIL_FROM","other@example.com"),("IC_R2_SECRET_ACCESS_KEY",""),("IC_STAGING_ALLOWED_RECIPIENTS","")]:
            cfg=self.env();cfg[key]=value
            with self.subTest(key=key),patch("boto3.client") as s3:
                with self.assertRaises(RuntimeConfigError) as error:prepare_runtime(cfg)
                self.assertNotIn("fixture-secret",str(error.exception))
                s3.assert_not_called()

    def test_missing_each_hosted_binding_or_secret_fails_closed(self):
        from app.staging_runtime import prepare_runtime,RuntimeConfigError
        for key in ("IC_STAGING_DB_HOST","IC_STAGING_DB_PORT","IC_STAGING_DB_NAME","IC_STAGING_DB_USER",
            "IC_R2_ENDPOINT","IC_R2_BUCKET","IC_STAGING_EMAIL_FROM","IC_GOOGLE_REDIRECT_URI",
            "IC_SECRET_KEY","IC_DATABASE_URL","IC_BREVO_API_KEY","IC_R2_ACCESS_KEY_ID",
            "IC_R2_SECRET_ACCESS_KEY","IC_GOOGLE_CLIENT_SECRET"):
            cfg=self.env();canary=cfg.get(key);del cfg[key]
            with self.subTest(key=key),patch("boto3.client") as s3,patch("pymysql.connect") as db:
                with self.assertRaises(RuntimeConfigError) as exc:prepare_runtime(cfg)
                self.assertNotIn(canary,str(exc.exception))
                s3.assert_not_called();db.assert_not_called()

    def test_environment_specific_target_validated_before_network(self):
        from app.staging_runtime import prepare_runtime,RuntimeConfigError
        cfg=self.env()
        cfg.update(IC_STAGING_DB_HOST="gateway-other.tidbcloud.com",IC_STAGING_DB_USER="fixture.ic_runtime",
            IC_DATABASE_URL=URL.create("mysql+pymysql",username="fixture.ic_runtime",password=token_urlsafe(24),host="gateway-other.tidbcloud.com",port=4000,database="interviewcrest_staging").render_as_string(hide_password=False))
        with patch("boto3.client"),patch("pymysql.connect") as connect:
            runtime=prepare_runtime(cfg)
            self.addCleanup(runtime.close);self.assertEqual(runtime.engine.url.host,"gateway-other.tidbcloud.com")
            connect.assert_not_called()
        for key,val in (("IC_R2_ENDPOINT","https://evil.example"),("IC_R2_BUCKET","production-media"),
                        ("IC_GOOGLE_REDIRECT_URI","https://other.example/callback"),("IC_STAGING_DB_NAME","interviewcrest_prod")):
            with self.subTest(key=key),patch("boto3.client") as s3:
                with self.assertRaises(RuntimeConfigError):prepare_runtime({**cfg,key:val})
                s3.assert_not_called()

    def test_explicit_catalog_seed_is_idempotent_and_preserves_conflict(self):
        from sqlalchemy import create_engine,select
        from app.db.models import Base,Category
        from app.db.session import build_session_factory
        from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
        from scripts.seed_staging_roles import seed_roles
        engine=create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine);factory=build_session_factory(engine)
        self.assertEqual(seed_roles(factory),len(GUEST_ROLE_NAMES))
        self.assertEqual(seed_roles(factory),0)
        with factory.begin() as db:
            row=db.scalar(select(Category).where(Category.slug==next(iter(GUEST_ROLE_NAMES))))
            row.name="Manual existing name"
        with self.assertRaises(ValueError):seed_roles(factory)
        with factory() as db:
            self.assertEqual(len(db.scalars(select(Category)).all()),len(GUEST_ROLE_NAMES))
            self.assertIn("Manual existing name",db.scalars(select(Category.name)).all())
