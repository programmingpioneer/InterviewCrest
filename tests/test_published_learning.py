import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import select,text
from app.web import app as preview
from app.connected_web import create_connected_app
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import Base,User,Category,LearningTopic,LearningQuestionRevision,LearningQuestionSource,LearningQuestionPublication,utcnow
from app.modules.learning.catalog import BY_SLUG
from app.modules.learning.fixture_topics import map_planned_fixture
from app.modules.learning.question_bank import create_question,create_revision,submit_review,review_revision,publish_revision,withdraw_question
from app.modules.learning.retrieval import list_published
from test_question_bank import payload

BASE="/api/v1/learning-hub/categories/"
URL=BASE+"software-engineering/topics/encapsulation/questions"
class PublishedRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        path=Path(self.temp.name)/"test.sqlite"
        engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
        Base.metadata.create_all(engine);engine.dispose()
        self.app=create_connected_app(path,"https://testserver")
        self.factory=self.app.state.session_factory
        with self.factory.begin() as db:
            db.add_all([User(id=i,email=f"staff{i}@example.invalid",name="Synthetic staff",role="admin",password_hash="fixture",verified_at=utcnow()) for i in (1,2)])
            for i,slug in enumerate(("software-engineering","hr-general"),1):
                c=BY_SLUG[slug];db.add(Category(id=i,slug=slug,name=c.name));db.flush()
                map_planned_fixture(db,i,slug)
            self.topic=db.scalar(select(LearningTopic.id).where(LearningTopic.category_id==1,LearningTopic.slug=="encapsulation"))
            self.other=db.scalar(select(LearningTopic.id).where(LearningTopic.category_id==1,LearningTopic.slug=="inheritance"))
        self.client=TestClient(self.app,base_url="https://testserver")
    def tearDown(self):
        self.client.close();self.app.state.engine.dispose();self.temp.cleanup()
    def create(self,db,slug,*,state="published",topic=None,**overrides):
        q=create_question(db,1,{"topic_id":topic or self.topic,"slug":slug})
        r=create_revision(db,1,q.id,payload(**overrides))
        if state!="draft":submit_review(db,1,q.id,r.version)
        if state in ("approved","rejected","published","withdrawn"):
            review_revision(db,2,q.id,r.version,{"approved":state!="rejected","note":"Synthetic test only"})
        if state in ("published","withdrawn"):publish_revision(db,2,q.id,r.version)
        if state=="withdrawn":withdraw_question(db,2,q.id,r.version)
        return q.id
    def test_publication_filter_and_exact_topic(self):
        with self.factory.begin() as db:
            for state in ("draft","review","approved","rejected","withdrawn"):
                self.create(db,state,state=state)
            ident=self.create(db,"visible",sample_answer="Literal <b>fixture</b>")
            self.create(db,"other-topic",topic=self.other)
            create_revision(db,1,ident,payload(sample_answer="PRIVATE NEXT DRAFT"))
        r=self.client.get(URL)
        self.assertEqual(r.status_code,200);self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual([x["slug"] for x in r.json()["items"]],["visible"])
        item=r.json()["items"][0]
        self.assertEqual(item["version"],1);self.assertEqual(item["sample_answer"],"Literal <b>fixture</b>")
        for field in ("author_id","reviewer_id","review_note","state"):
            self.assertNotIn(field,item)
        self.assertNotIn("PRIVATE NEXT DRAFT",r.text)
        self.assertEqual(self.client.get(BASE+"hr-general/topics/encapsulation/questions").status_code,404)
    def test_pagination_and_difficulty(self):
        with self.factory.begin() as db:
            for i in range(12):self.create(db,f"q-{i}",difficulty="advanced" if i%2 else "beginner")
        first=self.client.get(URL,params={"limit":4,"difficulty":"advanced"}).json()
        self.assertEqual(len(first["items"]),4);self.assertEqual(first["next_after"],first["items"][-1]["id"])
        second=self.client.get(URL,params={"limit":4,"difficulty":"advanced","after":first["next_after"]}).json()
        self.assertEqual(len(second["items"]),2);self.assertIsNone(second["next_after"])
        self.assertTrue(all(q["difficulty"]=="advanced" for q in first["items"]+second["items"]))
        self.assertEqual(len({q["id"] for q in first["items"]+second["items"]}),6)
        for args in ({"limit":11},{"limit":0},{"after":-1},{"difficulty":"expert"}):
            self.assertEqual(self.client.get(URL,params=args).status_code,422)
    def test_revision_replacement_and_withdrawal(self):
        with self.factory.begin() as db:qid=self.create(db,"visible")
        with self.factory.begin() as db:
            r=create_revision(db,1,qid,payload(sample_answer="Replacement fixture"))
            submit_review(db,1,qid,r.version);review_revision(db,2,qid,r.version,{"approved":True,"note":"Synthetic test only"})
            publish_revision(db,2,qid,r.version)
        result=self.client.get(URL).json()["items"]
        self.assertEqual(len(result),1);self.assertEqual(result[0]["version"],2)
        with self.factory.begin() as db:withdraw_question(db,2,qid,2)
        self.assertEqual(self.client.get(URL).json()["items"],[])
    def test_unmapped_and_disconnected(self):
        with TestClient(preview) as c:self.assertEqual(c.get(URL).status_code,503)
        r=self.client.get(BASE+"web-development/topics/frontend/questions")
        self.assertEqual(r.json()["status"],"unmapped");self.assertEqual(r.json()["items"],[])
    def test_mapping_conflict_and_corrupt_source_fail_closed(self):
        with self.factory.begin() as db:
            ident=self.create(db,"visible")
            db.delete(db.get(LearningQuestionSource,(ident,1,1)))
        r=self.client.get(URL)
        self.assertEqual(r.status_code,503);self.assertEqual(r.json()["detail"],"Reviewed content unavailable")
        with self.factory.begin() as db:
            db.get(LearningTopic,self.topic).title="Incorrect topic"
        self.assertEqual(self.client.get(URL).status_code,503)
    def test_pointer_to_unpublished_revision_excluded(self):
        with self.factory.begin() as db:
            qid=self.create(db,"draft",state="draft")
            db.add(LearningQuestionPublication(question_id=qid,version=1))
        self.assertEqual(self.client.get(URL).json()["items"],[])
    def test_read_only(self):
        self.assertEqual(self.client.post(URL,json={},headers={"Origin":"https://testserver"}).status_code,405)
        with self.factory.begin() as db:
            self.assertEqual(list_published(db,"software-engineering","encapsulation")["status"],"available")
            with self.assertRaises(ValueError):list_published(db,"software-engineering","encapsulation",limit=100)
