import io
import unittest
from sqlalchemy import create_engine, inspect, text
from app.db.models import Base
from scripts.staging_db_bootstrap import migrate_empty_database, render_mysql_upgrade, StagingBootstrapError

class StagingBootstrapTests(unittest.TestCase):
    def test_current_revisions_on_disposable_empty_sqlite(self):
        engine=create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        with engine.begin() as conn:
            version=migrate_empty_database(conn)
            self.assertEqual(version,"0021")
            actual=set(inspect(conn).get_table_names())
            self.assertEqual(actual,set(Base.metadata.tables)|{"alembic_version"})
            self.assertEqual(conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one(),"0021")

    def test_existing_schema_is_not_modified(self):
        engine=create_engine("sqlite:///:memory:")
        self.addCleanup(engine.dispose)
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE existing (id INTEGER PRIMARY KEY)"))
            conn.execute(text("INSERT INTO existing VALUES (1)"))
            with self.assertRaisesRegex(StagingBootstrapError,"empty"):
                migrate_empty_database(conn)
            self.assertEqual(inspect(conn).get_table_names(),["existing"])
            self.assertEqual(conn.execute(text("SELECT id FROM existing")).scalar_one(),1)

    def test_mysql_offline_shape_no_destructive_ddl(self):
        sql=render_mysql_upgrade()
        self.assertIn("CREATE TABLE",sql)
        self.assertIn("candidate_workspace_profiles",sql)
        self.assertIn("0021",sql)
        for forbidden in ("DROP TABLE", "DROP DATABASE", "TRUNCATE", "DELETE FROM"):
            self.assertNotIn(forbidden,sql.upper())

    def test_pending_mysql_plan_is_review_only_and_additive(self):
        sql=render_mysql_upgrade(starting_rev="0018")
        for name in ("welcome_mail_jobs","google_identity_links","google_login_attempts","workspace_media_objects"):
            self.assertIn("CREATE TABLE "+name,sql)
        for name in ("DROP TABLE","DROP DATABASE","TRUNCATE","DELETE FROM","CREATE TABLE ALEMBIC_VERSION","CREATE TABLE USERS"):
            self.assertNotIn(name,sql.upper())
        self.assertIn("0021",sql)

    def test_actual_tidb_server_identity(self):
        from scripts.staging_db_bootstrap import is_tidb_version
        self.assertTrue(is_tidb_version("8.0.11-TiDB-v8.5.3-serverless"))
        self.assertFalse(is_tidb_version("8.0.11"))
        self.assertFalse(is_tidb_version("Release Version: v8.5.3-serverless"))

    def test_missing_check_constraints_block_schema_acceptance(self):
        from sqlalchemy import CheckConstraint
        from scripts.staging_db_bootstrap import validate_check_inventory
        expected={c.name for t in Base.metadata.tables.values() for c in t.constraints if isinstance(c,CheckConstraint)}
        self.assertEqual(validate_check_inventory(expected),33)
        with self.assertRaisesRegex(StagingBootstrapError,"CHECK"):
            validate_check_inventory(expected-{"ck_user_role"})
