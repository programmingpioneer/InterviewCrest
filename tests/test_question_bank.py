import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from sqlalchemy import select,func,inspect,text
from alembic.config import Config
from alembic import command
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import (Base,User,Category,LearningTopic,LearningQuestionRevision,LearningQuestionSource,LearningQuestionPublication,AuditEvent,utcnow)
from app.modules.learning.question_bank import create_question,create_revision,submit_review,review_revision,publish_revision,withdraw_question,published_question
from app.modules.learning.topics import create_topic

def payload(**overrides):
    return dict(prompt="Explain the example concept.",sample_answer="Synthetic test answer.",explanation="Synthetic explanation.",example="Synthetic example.",follow_up="Synthetic follow-up?",common_mistake="Synthetic mistake.",difficulty="beginner",origin="original_practice",sources=[dict(kind="official_technical",title="Synthetic reference",url="https://example.invalid/reference",attribution="Synthetic test only",evidence_note="Fixture, not real evidence")])|overrides

class QuestionBankTests(unittest.TestCase):
    def setUp(self):
        self.engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)
        with self.factory.begin() as db:
            db.add_all([User(id=i,email=f"test{i}@example.invalid",name=f"Test {i}",password_hash="synthetic",role="admin" if i!=3 else "candidate",verified_at=utcnow() if i!=4 else None) for i in (1,2,3,4)])
            db.add(Category(id=1,slug="test",name="Test"));db.flush()
            self.topic=create_topic(db,{"category_id":1,"slug":"test","title":"Test"}).id
            self.qid=create_question(db,1,{"topic_id":self.topic,"slug":"example"}).id
    def tearDown(self):self.engine.dispose()
    def approve(self,db,version):
        submit_review(db,1,self.qid,version)
        review_revision(db,2,self.qid,version,{"approved":True,"note":"Synthetic fixture review"})
    def test_lifecycle_revision_and_withdrawal(self):
        with self.factory.begin() as db:
            r=create_revision(db,1,self.qid,payload());self.assertEqual(r.version,1)
            self.assertIsNone(published_question(db,self.qid))
            self.approve(db,1);self.assertIsNone(published_question(db,self.qid))
            publish_revision(db,2,self.qid,1)
            first=published_question(db,self.qid)
            self.assertEqual(first["version"],1);self.assertNotIn("review_note",first);self.assertNotIn("author_id",first)
            create_revision(db,1,self.qid,payload(sample_answer="Revised synthetic answer."))
            self.assertEqual(published_question(db,self.qid)["version"],1)
            self.approve(db,2);publish_revision(db,2,self.qid,2)
            self.assertEqual(published_question(db,self.qid)["sample_answer"],"Revised synthetic answer.")
            self.assertEqual(db.get(LearningQuestionRevision,(self.qid,1)).state,"superseded")
            withdraw_question(db,2,self.qid,2);self.assertIsNone(published_question(db,self.qid))
            self.assertEqual(db.get(LearningQuestionRevision,(self.qid,2)).state,"withdrawn")
            with self.assertRaises(ValueError):publish_revision(db,2,self.qid,1)
            with self.assertRaises(ValueError):publish_revision(db,2,self.qid,2)
    def test_staff_and_review_separation(self):
        with self.factory.begin() as db:
            for actor in (3,4,999,True):
                with self.assertRaises(PermissionError):create_revision(db,actor,self.qid,payload())
            create_revision(db,1,self.qid,payload())
            with self.assertRaises(ValueError):publish_revision(db,2,self.qid,1)
            with self.assertRaises(ValueError):submit_review(db,2,self.qid,1)
            submit_review(db,1,self.qid,1)
            with self.assertRaises(ValueError):review_revision(db,1,self.qid,1,{"approved":True,"note":"Self"})
            review_revision(db,2,self.qid,1,{"approved":False,"note":"Rejected fixture"})
            with self.assertRaises(ValueError):publish_revision(db,2,self.qid,1)
            self.assertIsNone(published_question(db,self.qid))
    def test_validation_and_provenance(self):
        with self.factory.begin() as db:
            for values in (dict(sources=[]),dict(origin="reported_experience"),dict(sources=[dict(payload()["sources"][0],url="javascript:alert(1)")]),dict(sources=[dict(payload()["sources"][0],url="https://user:pass@example.invalid/")]),dict(difficulty="expert"),dict(state="published")):
                with self.assertRaises(ValueError):create_revision(db,1,self.qid,payload(**values))
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningQuestionRevision)),0)
    def test_old_approval_cannot_override_latest(self):
        with self.factory.begin() as db:
            create_revision(db,1,self.qid,payload());self.approve(db,1)
            create_revision(db,1,self.qid,payload())
            with self.assertRaises(ValueError):publish_revision(db,2,self.qid,1)
            self.assertIsNone(published_question(db,self.qid))
    def test_failed_publication_rolls_back(self):
        with self.factory.begin() as db:
            create_revision(db,1,self.qid,payload());self.approve(db,1)
        with self.assertRaises(RuntimeError),self.factory.begin() as db:
            publish_revision(db,2,self.qid,1);raise RuntimeError("rollback")
        with self.factory.begin() as db:
            self.assertIsNone(published_question(db,self.qid))
            self.assertEqual(db.get(LearningQuestionRevision,(self.qid,1)).state,"approved")
            self.assertIsNone(db.scalar(select(AuditEvent).where(AuditEvent.action=="learning_question.published")))
    def test_missing_sources_fails_closed(self):
        with self.factory.begin() as db:
            create_revision(db,1,self.qid,payload());self.approve(db,1)
            db.delete(db.get(LearningQuestionSource,(self.qid,1,1)));db.flush()
            with self.assertRaises(ValueError):publish_revision(db,2,self.qid,1)
            self.assertIsNone(published_question(db,self.qid))

class BankMigrationTests(unittest.TestCase):
    def test_migration(self):
        with tempfile.TemporaryDirectory(prefix="ic-bank-migration-") as temp:
            url="sqlite:///"+(Path(temp)/"test.sqlite").as_posix()
            cfg=Config(str(Path(__file__).resolve().parents[1]/"alembic.ini"))
            with patch.dict("os.environ",{"IC_ENV":"test","IC_BASE_URL":"http://localhost","IC_DATABASE_URL":url,"IC_DATABASE_CA_FILE":""}):
                command.upgrade(cfg,"0006")
                engine=build_engine(Settings("test","http://localhost","",url))
                try:
                    with engine.begin() as c:
                        c.execute(text("INSERT INTO interview_categories (id,slug,name) VALUES (1,'existing','Existing')"))
                        c.execute(text("INSERT INTO learning_topics (id,category_id,slug,title,sort_order,created_at) VALUES (1,1,'root','Root',0,CURRENT_TIMESTAMP)"))
                    command.upgrade(cfg,"0007")
                    self.assertIn("learning_question_publications",inspect(engine).get_table_names())
                    with engine.begin() as c:
                        self.assertEqual(c.execute(text("SELECT title FROM learning_topics WHERE id=1")).scalar_one(),"Root")
                        c.execute(text("INSERT INTO learning_questions (topic_id,slug,created_at) VALUES (1,'fixture',CURRENT_TIMESTAMP)"))
                    with self.assertRaisesRegex(RuntimeError,"nonempty"):command.downgrade(cfg,"0006")
                    with engine.begin() as c:c.execute(text("DELETE FROM learning_questions WHERE slug='fixture'"))
                    command.downgrade(cfg,"0006")
                    self.assertNotIn("learning_questions",inspect(engine).get_table_names())
                    command.upgrade(cfg,"0007")
                    self.assertIn("learning_question_sources",inspect(engine).get_table_names())
                finally:engine.dispose()
