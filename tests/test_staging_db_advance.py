"""Review-only plan and verification behavior; no cloud writes in tests."""
import importlib.util
import unittest
from unittest.mock import Mock
from sqlalchemy import create_engine

class AdvanceTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("scripts.staging_db_advance"))
        from scripts import staging_db_advance
        self.advance=staging_db_advance

    def test_only_approved_additive_objects_and_schema_qualified(self):
        groups=self.advance.build_plan()
        self.assertEqual([(g[0],g[1],len(g[2])) for g in groups],
                         [("0018","0019",2),("0019","0020",3),("0020","0021",3)])
        for previous,revision,statements in groups:
            for sql in statements:
                self.assertIn("`interviewcrest_staging`.",sql)
                self.assertTrue(sql.startswith(("CREATE TABLE ","CREATE INDEX ")))
                self.assertNotIn("UPDATE",sql.split("\n",1)[0])
                self.assertNotIn("REFERENCES users",sql)
        self.assertIn("REFERENCES `interviewcrest_staging`.`users`",groups[0][2][0])

    def test_baseline_and_final_metadata_rehearsal(self):
        first=self.advance.expected_inventory("0018")
        last=self.advance.expected_inventory("0021")
        self.assertEqual((len(first["tables"]), len(first["checks"])),(33,28))
        self.assertEqual((len(last["tables"]), len(last["checks"])),(37,33))
        self.assertEqual(set(last["tables"])-set(first["tables"]),
                         {"welcome_mail_jobs","google_identity_links","google_login_attempts","workspace_media_objects"})

    def test_failed_inventory_never_stamps_or_executes_later_revisions(self):
        conn=Mock()
        def failure(*a,**kw):raise self.advance.AdvanceError("inventory mismatch")
        group=self.advance.build_plan()[0]
        with self.assertRaises(self.advance.AdvanceError):
            self.advance.apply_group(conn,group,verify=failure)
        self.assertEqual(conn.exec_driver_sql.call_count,2)
        conn.execute.assert_not_called()
        conn.commit.assert_not_called()

    def test_runtime_absence_uses_exact_scoped_account_count(self):
        conn=Mock()
        conn.execute.return_value.scalar_one.return_value=0
        self.advance.ensure_runtime_absent(conn)
        self.assertIn("mysql.user",str(conn.execute.call_args.args[0]))
        self.assertEqual(conn.execute.call_args.args[1],{"account":self.advance.STAGING_RUNTIME_USER})
        conn.execute.return_value.scalar_one.return_value=1
        with self.assertRaisesRegex(self.advance.AdvanceError,"exists"):
            self.advance.ensure_runtime_absent(conn)

    def test_runtime_create_grant_and_inspection_escape_mysql_percent(self):
        from sqlalchemy.dialects.mysql import pymysql
        conn=Mock()
        self.advance.create_runtime_user(conn,"fixture-not-real")
        calls=conn.execute.call_args_list
        self.assertEqual(len(calls),2)
        create=str(calls[0].args[0].compile(dialect=pymysql.dialect()))
        grant=str(calls[1].args[0].compile(dialect=pymysql.dialect()))
        self.assertIn("@'%%'",create)
        self.assertIn("@'%%'",grant)
        self.assertIn("IDENTIFIED BY %s",create)
        self.assertNotIn("IF NOT EXISTS",create)
        self.assertNotIn("fixture-not-real",create)
        self.assertEqual(calls[0].args[1],{"password":"fixture-not-real"})
        self.assertIn("ON `interviewcrest_staging`.*",grant)

if __name__=="__main__":unittest.main()
