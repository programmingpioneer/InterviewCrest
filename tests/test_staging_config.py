import unittest
import ssl
import os
import contextlib
import io
from unittest.mock import patch
import certifi
from app.core import staging
from app.core.config import Settings
from app.db.session import build_engine

class StagingConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "IC_ENV": "staging",
            "IC_BASE_URL": "https://staging.example.invalid",
            "IC_SECRET_KEY": bytes(range(32)).hex(),
            "IC_DATABASE_URL": "mysql+pymysql://stage_user:fixturepassword@db.example.invalid/staging",
            "IC_DATABASE_CA_FILE": certifi.where(),
            "IC_BREVO_API_KEY": "fixture-mail-key",
            "IC_EMAIL_FROM": "practice@example.com",
        }

    def test_complete_settings_and_secret_redaction(self):
        config = staging.load_staging_settings(self.env)
        self.assertEqual(config.settings.environment, "staging")
        self.assertEqual(config.otp_secret, bytes(range(32)))
        for value in (self.env["IC_SECRET_KEY"], "fixturepassword", "fixture-mail-key"):
            self.assertNotIn(value, repr(config))

    def test_required_config_has_no_fallback(self):
        for key in self.env:
            with self.subTest(key=key):
                invalid = dict(self.env)
                del invalid[key]
                with self.assertRaisesRegex(ValueError, key):
                    staging.load_staging_settings(invalid)

    def test_bad_config_fails_without_echoing_input(self):
        invalids = {
            "IC_ENV": ["development", "production"],
            "IC_BASE_URL": ["http://example.invalid", "https://user:leak@example.invalid", "https://localhost", "https://127.0.0.1", "https://[::1]", "https://example.invalid/path", "https://example.invalid:invalid"],
            "IC_SECRET_KEY": ["short", "00"*32, "z"*64],
            "IC_DATABASE_URL": ["sqlite:///x", "mysql+pymysql://u:leak@h/db?ssl_disabled=true", "mysql+pymysql://u@h/db", "mysql+pymysql://u:leak@h:bad/db"],
            "IC_DATABASE_CA_FILE": ["missing-ca-fixture.pem"],
            "IC_BREVO_API_KEY": ["bad\\nkey","   "],
            "IC_EMAIL_FROM": ["bad", "hello@example.invalid\\nBcc: leak@example.invalid"],
        }
        for key, values in invalids.items():
            for value in values:
                with self.subTest(key=key):
                    with self.assertRaisesRegex(ValueError, key) as caught:
                        staging.load_staging_settings(dict(self.env, **{key:value}))
                    self.assertNotIn("leak", str(caught.exception))

    def test_engine_is_lazy_tls_verified_and_disposed(self):
        config = staging.load_staging_settings(self.env)
        with patch("pymysql.connect", side_effect=RuntimeError("network forbidden")) as connect:
            engine = staging.prepare_staging_database(config)
            try:
                self.assertEqual(engine.url.drivername, "mysql+pymysql")
                self.assertTrue(engine.hide_parameters)
                self.assertTrue(engine.pool._pre_ping)
                self.assertEqual(engine.pool.size(), 5)
                self.assertEqual(engine.pool.checkedout(), 0)
                connect.assert_not_called()
                # The dialect forwards the explicit verified TLS context.
                args, kwargs = engine.dialect.create_connect_args(engine.url)
                self.assertEqual(kwargs["host"], "db.example.invalid")
                with self.assertRaisesRegex(RuntimeError,"network forbidden"):
                    engine.pool._creator()
                tls = connect.call_args.kwargs["ssl"]
                self.assertTrue(tls.check_hostname)
                self.assertEqual(tls.verify_mode, ssl.CERT_REQUIRED)
                self.assertEqual(connect.call_args.kwargs["connect_timeout"], 10)
            finally:
                engine.dispose()

    def test_cli_no_network_or_secret_output(self):
        from scripts.check_staging_config import main
        out = io.StringIO()
        with patch.dict(os.environ, self.env, clear=True), contextlib.redirect_stdout(out):
            with patch("pymysql.connect", side_effect=AssertionError("no network")) as connect:
                self.assertEqual(main(), 0)
                connect.assert_not_called()
        self.assertIn("configuration only", out.getvalue())
        for value in self.env.values():
            if value not in ("staging",):
                self.assertNotIn(value, out.getvalue())
        out = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(out):
            self.assertEqual(main(), 1)
        self.assertIn("IC_ENV", out.getvalue())

    def test_sqlite_cannot_be_used_in_staging_directly(self):
        with self.assertRaisesRegex(ValueError, "SQLite"):
            build_engine(Settings("staging", "https://example.invalid", "fixture", "sqlite:///:memory:"))

if __name__ == "__main__":
    unittest.main()
