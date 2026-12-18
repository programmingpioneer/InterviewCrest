import unittest
from fastapi.testclient import TestClient
from sqlalchemy import select,func
from app.web import app
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import Base,Category,LearningTopic
from app.modules.learning.catalog import CATEGORIES,BY_SLUG
from app.modules.learning.planned_topics import TOPICS,flatten,find_topic
from app.modules.learning.fixture_topics import map_planned_fixture
from app.modules.learning.topics import create_topic

class PlannedTaxonomyTests(unittest.TestCase):
    def test_catalog_routes_and_nested_selection(self):
        with TestClient(app) as client:
            for c in CATEGORIES:
                response=client.get("/api/v1/learning-hub/categories/"+c.slug+"/topics")
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()["status"],"planned_taxonomy")
                self.assertEqual([n["title"] for n in response.json()["topics"]],list(c.scope))
                for node,_,_,_ in flatten(TOPICS[c.slug]):
                    detail=client.get(f"/learning-hub/{c.slug}/{node.slug}")
                    self.assertEqual(detail.status_code,200)
                    self.assertIn("Topic preparation",detail.text)
                    self.assertIn('id="topic-reader"',detail.text)
                    self.assertIn("not published lessons or verified interview questions",detail.text)
            self.assertEqual(client.get("/learning-hub/hr-general/encapsulation").status_code,404)
            self.assertEqual(client.get("/api/v1/learning-hub/categories/unknown/topics").status_code,404)
            self.assertEqual(client.post("/api/v1/learning-hub/categories/software-engineering/topics",json={}).status_code,405)
            detail=client.get("/learning-hub/software-engineering/encapsulation").text
            self.assertIn('class="topic-branch" open',detail)
            self.assertIn('href="/learning-hub/software-engineering/encapsulation" aria-current="page"',detail)
            self.assertEqual([n.title for n in find_topic("software-engineering","encapsulation")],["Object-oriented programming","Encapsulation"])

class TopicFixtureTests(unittest.TestCase):
    def setUp(self):
        self.engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)
        with self.factory.begin() as db:
            db.add_all([Category(id=i,slug=c.slug,name=c.name) for i,c in enumerate(CATEGORIES,1)])
    def tearDown(self):self.engine.dispose()
    def test_all_categories_repeat_mapping_and_parent_integrity(self):
        with self.factory.begin() as db:
            total=0
            for i,c in enumerate(CATEGORIES,1):
                n=map_planned_fixture(db,i,c.slug)
                total+=n
                self.assertEqual(n,len(list(flatten(TOPICS[c.slug]))))
                self.assertEqual(map_planned_fixture(db,i,c.slug),0)
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningTopic)),total)
            cid=next(i for i,c in enumerate(CATEGORIES,1) if c.slug=="software-engineering")
            topic=db.scalar(select(LearningTopic).where(LearningTopic.category_id==cid,LearningTopic.slug=="encapsulation"))
            parent=db.get(LearningTopic,topic.parent_id)
            self.assertEqual(parent.slug,"object-oriented-programming")
    def test_mismatch_and_conflict_no_insert(self):
        with self.factory.begin() as db:
            with self.assertRaises(ValueError):map_planned_fixture(db,1,"software-engineering")
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningTopic)),0)
            create_topic(db,{"category_id":1,"slug":"admission","title":"Different title"})
            with self.assertRaisesRegex(ValueError,"conflicts"):map_planned_fixture(db,1,"university-admission")
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningTopic)),1)
    def test_unexpected_existing_topic_rejected(self):
        with self.factory.begin() as db:
            create_topic(db,{"category_id":1,"slug":"unrelated","title":"Unrelated"})
            with self.assertRaisesRegex(ValueError,"Unexpected"):map_planned_fixture(db,1,"university-admission")
            self.assertEqual(db.scalar(select(func.count()).select_from(LearningTopic)),1)
if __name__=="__main__":unittest.main()
