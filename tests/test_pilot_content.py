import unittest
from pathlib import Path
from sqlalchemy import select,func
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import Base,User,Category,LearningTopic,LearningQuestionRevision,LearningQuestionPublication,utcnow
from app.modules.learning.catalog import BY_SLUG
from app.modules.learning.fixture_topics import map_planned_fixture
from app.modules.learning.question_bank import create_question,create_revision,submit_review,published_question
from app.modules.learning.pilot_manifest import read_pilot_manifest,PilotManifest

ROOT=Path(__file__).resolve().parents[1]
class PilotTests(unittest.TestCase):
    def test_manifest(self):
        m=read_pilot_manifest(ROOT/"docs/content/pilot-2026-12-18-01.json")
        self.assertEqual(len(m.items),8)
        self.assertEqual({i.revision.difficulty for i in m.items},{"beginner","intermediate","advanced"})
        self.assertEqual(sum(i.revision.origin=="reported_experience" for i in m.items),1)
        raw=m.model_dump();raw["status"]="published"
        with self.assertRaises(ValueError):PilotManifest.model_validate(raw)
        raw=m.model_dump();raw["items"].append(raw["items"][0])
        with self.assertRaises(ValueError):PilotManifest.model_validate(raw)
        raw=m.model_dump();raw["items"][0]["topic_slug"]="nonexistent"
        with self.assertRaises(ValueError):PilotManifest.model_validate(raw)
    def test_disposable_review_queue_rehearsal(self):
        m=read_pilot_manifest(ROOT/"docs/content/pilot-2026-12-18-01.json")
        engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        Base.metadata.create_all(engine);factory=build_session_factory(engine)
        try:
            with factory.begin() as db:
                db.add(User(id=1,email="editor@example.invalid",name="Fixture editor",role="admin",password_hash="fixture-only",verified_at=utcnow()))
                ids={}
                for slug in sorted({i.category_slug for i in m.items}):
                    c=BY_SLUG[slug]
                    row=Category(slug=c.slug,name=c.name);db.add(row);db.flush()
                    ids[slug]=row.id;map_planned_fixture(db,row.id,slug)
                for item in m.items:
                    topic=db.scalar(select(LearningTopic).where(LearningTopic.category_id==ids[item.category_slug],LearningTopic.slug==item.topic_slug))
                    q=create_question(db,1,{"topic_id":topic.id,"slug":item.question_slug})
                    r=create_revision(db,1,q.id,item.revision.model_dump())
                    submit_review(db,1,q.id,r.version)
                    self.assertIsNone(published_question(db,q.id))
                self.assertEqual(db.scalar(select(func.count()).select_from(LearningQuestionRevision).where(LearningQuestionRevision.state=="review")),8)
                self.assertEqual(db.scalar(select(func.count()).select_from(LearningQuestionPublication)),0)
        finally:engine.dispose()
