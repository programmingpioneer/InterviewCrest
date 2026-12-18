import unittest
from sqlalchemy import text
from app.core.config import Settings
from app.db.session import build_engine

class DatabaseFoundationTests(unittest.TestCase):
    def test_sqlite_foreign_keys(self):
        engine = build_engine(Settings("test", "http://localhost", "", "sqlite:///:memory:"))
        try:
            with engine.connect() as conn:
                self.assertEqual(conn.execute(text("PRAGMA foreign_keys")).scalar(), 1)
        finally:
            engine.dispose()

    def test_production_sqlite_rejected(self):
        with self.assertRaises(ValueError):
            build_engine(Settings("production", "https://example.invalid", "x"*32, "sqlite:///:memory:"))

    def test_missing_url_rejected(self):
        with self.assertRaises(ValueError):
            build_engine(Settings("test", "http://localhost", "", ""))

    def test_insecure_query_rejected(self):
        with self.assertRaises(ValueError):
            build_engine(Settings("production", "https://example.invalid", "x"*32,
                                  "mysql+pymysql://u:p@example.invalid/db?ssl_disabled=true"))
