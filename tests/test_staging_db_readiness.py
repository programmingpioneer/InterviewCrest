"""Readiness verifies the exact staging target without mutating it."""
import io
import ssl
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch
import certifi
from sqlalchemy import CheckConstraint
from sqlalchemy.engine import URL
from app.core import staging_db as db
from app.db.models import Base

HOST = "gateway01.ap-southeast-1.prod.aws.tidbcloud.com"
DB = "interviewcrest_staging"
USER = "3ecbfLUTjzJ6pdp.ic_runtime"
IDENTITY = USER + "@%"
USAGE = f"GRANT USAGE ON *.* TO '{USER}'@'%'"
DML = f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{DB}`.* TO '{USER}'@'%'"

class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.url = URL.create("mysql+pymysql", username=USER, password="fixturepassword",
                              host=HOST, port=4000, database=DB)
        self.tables = set(Base.metadata.tables) | {"alembic_version"}
        self.checks = {c.name for t in Base.metadata.tables.values()
                       for c in t.constraints if isinstance(c, CheckConstraint)}

    def test_exact_dedicated_runtime_target_and_no_connection(self):
        db.validate_runtime_target(self.url)
        invalids = [self.url.set(host="other.example.invalid"),
                    self.url.set(database="interviewcrest_prod"),
                    self.url.set(username="3ecbfLUTjzJ6pdp.root"),
                    self.url.set(username="other.ic_runtime"),
                    self.url.set(port=3306),
                    self.url.set(query={"ssl_disabled":"true"})]
        for target in invalids:
            with self.subTest(target=target.render_as_string(hide_password=True)):
                with self.assertRaises(db.StagingDatabaseError):
                    db.validate_runtime_target(target)
        engine = Mock(url=invalids[0])
        with self.assertRaises(db.StagingDatabaseError):
            db.verify_staging_database(engine)
        engine.connect.assert_not_called()
        with patch("pymysql.connect",side_effect=AssertionError("no network")) as connect:
            lazy=db.prepare_runtime_engine(self.url.render_as_string(hide_password=False),certifi.where())
            self.addCleanup(lazy.dispose)
            self.assertEqual(lazy.pool.checkedout(),0)
            connect.assert_not_called()

    def test_grants_allow_only_exact_runtime_dml_and_usage(self):
        db.validate_runtime_grants([USAGE,DML])
        db.validate_runtime_grants([USAGE,
            DML.replace("SELECT, INSERT, UPDATE, DELETE", "SELECT, INSERT"),
            DML.replace("SELECT, INSERT, UPDATE, DELETE", "UPDATE, DELETE")])
        invalid = [
            [USAGE], [DML.replace("DELETE", "DROP")],
            [DML.replace("SELECT, INSERT, UPDATE, DELETE", "ALL PRIVILEGES")],
            [DML + " WITH GRANT OPTION"],
            [DML,DML.replace(DB,"another_database")],
            [DML,DML.replace(f"`{DB}`.*","*.*")],
            [DML, f"GRANT 'admin'@'%' TO '{USER}'@'%'"],
            [DML.replace(USER,"different_user")],
        ]
        for grants in invalid:
            with self.subTest(grants=grants), self.assertRaises(db.StagingDatabaseError):
                db.validate_runtime_grants(grants)

    def test_schema_check_is_dynamic_and_fails_closed(self):
        db.validate_schema_inventory(self.tables,self.checks)
        for tables,checks in [(self.tables-{"users"},self.checks),
                             (self.tables|{"unexpected"},self.checks),
                             (self.tables,self.checks-{"ck_user_role"})]:
            with self.subTest(tables=len(tables),checks=len(checks)),self.assertRaises(db.StagingDatabaseError):
                db.validate_schema_inventory(tables,checks)

    def test_readiness_uses_selects_and_show_only_and_verified_tls(self):
        engine = Mock(url=self.url)
        conn = Mock()
        context=Mock()
        context.__enter__=Mock(return_value=conn)
        context.__exit__=Mock(return_value=False)
        engine.connect.return_value=context
        sock=Mock(spec=ssl.SSLSocket)
        sock.context=ssl.create_default_context()
        sock.cipher.return_value=("fixture-cipher","TLSv1.3",256)
        sock.getpeercert.return_value={"subject":(("commonName","staging"),)}
        conn.connection=SimpleNamespace(driver_connection=SimpleNamespace(_sock=sock))
        head=db.current_revision()
        values={"SELECT DATABASE()":DB,"SELECT CURRENT_USER()":IDENTITY,
                "SELECT VERSION()":"8.0.11-TiDB-v8.5.3-serverless",
                "SELECT @@GLOBAL.tidb_enable_check_constraint":1,
                "SELECT version_num FROM alembic_version":head}
        statements=[]
        def execute(statement,params=None):
            s=str(statement)
            statements.append(s)
            result=Mock()
            if s in values:
                result.scalar_one.return_value=values[s]
            elif s=="SHOW GRANTS":
                result.scalars.return_value=iter([USAGE,DML])
            elif "information_schema.check_constraints" in s:
                self.assertEqual(params,{"schema":DB})
                result.scalars.return_value=iter(self.checks)
            else:
                self.fail("Unexpected SQL: "+s)
            return result
        conn.execute.side_effect=execute
        with patch.object(db,"inspect",return_value=SimpleNamespace(get_table_names=lambda:list(self.tables),
                                                                      get_view_names=lambda:[])):
            result=db.verify_staging_database(engine)
            self.assertEqual(result["revision"],head)
            self.assertEqual(result["tables"],len(self.tables))
            self.assertEqual(result["checks"],len(self.checks))
            self.assertTrue(all(s.startswith(("SELECT ","SHOW ")) for s in statements))
            values["SELECT version_num FROM alembic_version"]="0018"
            with self.assertRaisesRegex(db.StagingDatabaseError,"revision"):
                db.verify_staging_database(engine)
            values["SELECT version_num FROM alembic_version"]=head
            sock.getpeercert.return_value={}
            with self.assertRaisesRegex(db.StagingDatabaseError,"TLS"):
                db.verify_staging_database(engine)

    def test_cli_missing_environment_is_redacted_and_never_connects(self):
        from scripts.check_staging_db import main
        output=io.StringIO()
        with patch.dict("os.environ",{},clear=True), redirect_stdout(output), patch.object(db,"build_engine") as build:
            self.assertEqual(main(),1)
            build.assert_not_called()
        self.assertNotIn("fixturepassword",output.getvalue())
        self.assertIn("IC_ENV",output.getvalue())
        engine=Mock(url=self.url)
        engine.connect.side_effect=ValueError("secret fixturepassword")
        with self.assertRaises(db.StagingDatabaseError) as caught:
            db.verify_staging_database(engine)
        self.assertNotIn("fixturepassword",str(caught.exception))

if __name__=="__main__":
    unittest.main()
