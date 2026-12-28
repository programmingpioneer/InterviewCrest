import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from alembic.config import Config
from alembic import command
from sqlalchemy import inspect,text
from app.core.config import Settings
from app.db.session import build_engine

class LearningMigrationTests(unittest.TestCase):
    def test_guarded_upgrade_downgrade(self):
        with tempfile.TemporaryDirectory(prefix="ic-topic-migration-") as temp:
            url="sqlite:///"+(Path(temp)/"test.sqlite").as_posix()
            settings=Settings("test","http://localhost","",url)
            cfg=Config(str(Path(__file__).resolve().parents[1]/"alembic.ini"))
            with patch.dict("os.environ",{"IC_ENV":"test","IC_BASE_URL":"http://localhost","IC_DATABASE_URL":url,"IC_DATABASE_CA_FILE":""}):
                command.upgrade(cfg,"0005")
                engine=build_engine(settings)
                try:
                    with engine.begin() as c:
                        c.execute(text("INSERT INTO interview_categories (id,slug,name) VALUES (1,'existing','Existing category')"))
                    command.upgrade(cfg,"0006")
                    self.assertIn("learning_topics",inspect(engine).get_table_names())
                    with engine.begin() as c:
                        self.assertEqual(c.execute(text("SELECT name FROM interview_categories WHERE id=1")).scalar_one(),"Existing category")
                        c.execute(text("INSERT INTO learning_topics (category_id,slug,title,sort_order,created_at) VALUES (1,'root','Root',0,CURRENT_TIMESTAMP)"))
                    with self.assertRaisesRegex(RuntimeError,"nonempty"):command.downgrade(cfg,"0005")
                    with engine.begin() as c:
                        self.assertEqual(c.execute(text("SELECT COUNT(*) FROM learning_topics")).scalar_one(),1)
                        c.execute(text("DELETE FROM learning_topics WHERE slug='root'"))
                    command.downgrade(cfg,"0005")
                    self.assertNotIn("learning_topics",inspect(engine).get_table_names())
                    command.upgrade(cfg,"0006")
                    self.assertIn("learning_topics",inspect(engine).get_table_names())
                finally:engine.dispose()

    def test_workspace_profile_additive_migration_preserves_existing(self):
        from app.db.models import CandidateWorkspaceProfile
        with tempfile.TemporaryDirectory(prefix="ic-workspace-migration-") as temp:
            url="sqlite:///"+(Path(temp)/"test.sqlite").as_posix()
            cfg=Config(str(Path(__file__).resolve().parents[1]/"alembic.ini"))
            settings=Settings("test","http://localhost","",url)
            with patch.dict("os.environ",{"IC_ENV":"test","IC_BASE_URL":"http://localhost","IC_DATABASE_URL":url,"IC_DATABASE_CA_FILE":""}):
                command.upgrade(cfg,"0012")
                engine=build_engine(settings)
                try:
                    with engine.begin() as connection:
                        connection.execute(text("INSERT INTO users(id,name,email,password_hash,role,created_at,verified_at) VALUES (1,'Existing','existing@example.com','unused','candidate',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
                        connection.execute(text("INSERT INTO candidate_preferences(user_id,level) VALUES (1,'entry')"))
                    command.upgrade(cfg,"0013")
                    self.assertIn("candidate_workspace_profiles",inspect(engine).get_table_names())
                    with engine.begin() as connection:
                        self.assertEqual(connection.execute(text("SELECT name FROM users WHERE id=1")).scalar_one(),"Existing")
                        self.assertEqual(connection.execute(text("SELECT level FROM candidate_preferences WHERE user_id=1")).scalar_one(),"entry")
                        connection.execute(CandidateWorkspaceProfile.__table__.insert().values(user_id=1,handle="existing"))
                    with self.assertRaisesRegex(RuntimeError,"Preserve saved workspace profiles"):command.downgrade(cfg,"0012")
                    with engine.begin() as connection:
                        self.assertEqual(connection.execute(text("SELECT handle FROM candidate_workspace_profiles")).scalar_one(),"existing")
                finally:engine.dispose()
    def test_public_share_migration_preserves_profiles_and_guards_visibility(self):
        from app.db.models import CandidateWorkspaceProfile
        with tempfile.TemporaryDirectory(prefix="ic-sharing-migration-") as temp:
            url="sqlite:///"+(Path(temp)/"test.sqlite").as_posix()
            cfg=Config(str(Path(__file__).resolve().parents[1]/"alembic.ini"))
            settings=Settings("test","http://localhost","",url)
            with patch.dict("os.environ",{"IC_ENV":"test","IC_BASE_URL":"http://localhost","IC_DATABASE_URL":url,"IC_DATABASE_CA_FILE":""}):
                command.upgrade(cfg,"0013")
                engine=build_engine(settings)
                try:
                    with engine.begin() as c:
                        c.execute(text("INSERT INTO users(id,name,email,password_hash,role,created_at,verified_at) VALUES (1,'Existing','existing@example.com','unused','candidate',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"))
                        c.execute(CandidateWorkspaceProfile.__table__.insert().values(user_id=1,handle="existing"))
                    command.upgrade(cfg,"0014")
                    self.assertIn("workspace_shared_sessions",inspect(engine).get_table_names())
                    with engine.begin() as c:
                        self.assertEqual(c.execute(text("SELECT handle FROM candidate_workspace_profiles")).scalar_one(),"existing")
                        self.assertFalse(c.execute(text("SELECT public_enabled FROM candidate_workspace_profiles")).scalar_one())
                        c.execute(text("UPDATE candidate_workspace_profiles SET public_enabled=1"))
                    with self.assertRaisesRegex(RuntimeError,"Disable public profiles"):
                        command.downgrade(cfg,"0013")
                    with engine.begin() as c:
                        c.execute(text("UPDATE candidate_workspace_profiles SET public_enabled=0"))
                    command.downgrade(cfg,"0013")
                    self.assertNotIn("workspace_shared_sessions",inspect(engine).get_table_names())
                finally:engine.dispose()
