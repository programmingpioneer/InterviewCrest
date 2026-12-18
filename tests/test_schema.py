import unittest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import Base

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.engine = build_engine(Settings("test", "http://localhost", "", "sqlite:///:memory:"))
        Base.metadata.create_all(self.engine)
    def tearDown(self):
        self.engine.dispose()
    def test_table_count(self):
        self.assertEqual(len(inspect(self.engine).get_table_names()), 23)
        self.assertIn("interview_requests", inspect(self.engine).get_table_names())
        self.assertIn("ai_question_jobs", inspect(self.engine).get_table_names())
    def test_orphan_rejected(self):
        with self.assertRaises(IntegrityError), self.engine.begin() as c:
            c.execute(text("INSERT INTO interview_turns (session_id, sequence, speaker, content) VALUES (999,0,'ai','test')"))
    def test_invalid_role_rejected(self):
        with self.assertRaises(IntegrityError), self.engine.begin() as c:
            c.execute(text("INSERT INTO users (email,name,password_hash,role,created_at) VALUES ('test@example.invalid','Test','dummy','root',CURRENT_TIMESTAMP)"))
    def test_duplicate_email_rejected(self):
        with self.assertRaises(IntegrityError), self.engine.begin() as c:
            q=text("INSERT INTO users (email,name,password_hash,role,created_at) VALUES ('test@example.invalid','Test','dummy','candidate',CURRENT_TIMESTAMP)")
            c.execute(q)
            c.execute(q)
