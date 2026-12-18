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
