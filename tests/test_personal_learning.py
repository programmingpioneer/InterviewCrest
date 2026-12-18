import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from sqlalchemy import select,text,inspect
from alembic.config import Config
from alembic import command
from app.core.config import Settings
from app.db.session import build_engine
from app.db.models import User,SavedLearningQuestion,StudiedLearningQuestion,utcnow
from app.modules.auth.service import issue_session
from app.modules.learning.question_bank import create_revision,submit_review,review_revision,publish_revision,withdraw_question
import test_published_learning as retrieval_fixture
from test_question_bank import payload

BASE="/api/v1/learning-state"
ORIGIN={"Origin":"https://testserver"}

class PersonalLearningTests(unittest.TestCase):
    def setUp(self):
        self.fixture=retrieval_fixture.PublishedRetrievalTests();self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.client=self.fixture.client
        self.factory=self.fixture.factory
        with self.factory.begin() as db:
            for i in (3,4):
                db.add(User(id=i,email=f"candidate{i}@example.invalid",name="Test candidate",role="candidate",password_hash="fixture",verified_at=utcnow()))
            db.flush()
            self.tokens={i:issue_session(db,db.get(User,i)) for i in (3,4)}
            self.q=self.fixture.create(db,"published-question")
            self.draft=self.fixture.create(db,"private-draft",state="draft")
    def login(self,i):
        self.client.cookies.set("ic_session",self.tokens[i])
    def put(self,q,kind,enabled=True,version=1,headers=ORIGIN,**extra):
        return self.client.put(f"{BASE}/questions/{q}/{kind}",json={"enabled":enabled,"version":version,**extra},headers=headers)
    def state(self):
        return self.client.get(BASE+"/questions",params={"ids":self.q}).json()["items"][0]
    def progress(self):
        return self.client.get(BASE+"/progress/software-engineering/encapsulation").json()
    def test_auth_and_origin_and_validation(self):
        self.assertEqual(self.client.get(BASE+"/saved").status_code,401)
        self.assertEqual(self.put(self.q,"saved").status_code,401)
        self.login(3)
        self.assertEqual(self.put(self.q,"saved",headers={}).status_code,403)
        self.assertEqual(self.put(self.q,"saved",user_id=4).status_code,422)
        self.assertEqual(self.put(self.q,"studied",version=0).status_code,422)
        self.assertEqual(self.put(self.draft,"saved").status_code,404)
        self.assertEqual(self.put(self.draft,"studied").status_code,404)
        self.assertEqual(self.client.get(BASE+"/questions",params=[("ids",i) for i in range(1,12)]).status_code,422)
    def test_owner_isolation_and_idempotency(self):
        self.login(3)
        for _ in range(2):
            self.assertEqual(self.put(self.q,"saved").status_code,200)
            self.assertEqual(self.put(self.q,"studied").status_code,200)
        self.assertEqual(self.state(),{"id":self.q,"saved":True,"studied_version":1})
        self.assertEqual(self.progress(),{"status":"available","published":1,"studied":1})
        self.assertEqual(len(self.client.get(BASE+"/saved").json()["items"]),1)
        self.login(4)
        self.assertEqual(self.state(),{"id":self.q,"saved":False,"studied_version":None})
        self.assertEqual(self.progress()["studied"],0)
        self.assertEqual(self.client.get(BASE+"/saved").json()["items"],[])
        self.put(self.q,"saved",False);self.put(self.q,"studied",False)
        self.login(3)
        self.assertTrue(self.state()["saved"]);self.assertEqual(self.state()["studied_version"],1)
        self.assertEqual(self.put(self.q,"saved",False).status_code,200)
        self.assertEqual(self.put(self.q,"studied",False).status_code,200)
        self.assertEqual(self.progress()["studied"],0)
    def test_revision_and_withdrawal(self):
        self.login(3);self.put(self.q,"saved");self.put(self.q,"studied")
        with self.factory.begin() as db:
            r=create_revision(db,1,self.q,payload(sample_answer="New revision"))
            submit_review(db,1,self.q,r.version);review_revision(db,2,self.q,r.version,{"approved":True,"note":"Synthetic test"})
            publish_revision(db,2,self.q,r.version)
        self.assertEqual(self.progress()["studied"],0)
        self.assertEqual(self.state()["studied_version"],1)
        self.assertEqual(self.put(self.q,"studied",version=1).status_code,409)
        self.assertEqual(self.put(self.q,"studied",version=2).status_code,200)
        self.assertEqual(self.put(self.q,"studied",False,version=1).status_code,409)
        self.assertEqual(self.progress()["studied"],1)
        with self.factory.begin() as db:withdraw_question(db,2,self.q,2)
        item=self.client.get(BASE+"/saved").json()["items"][0]
        self.assertFalse(item["available"]);self.assertNotIn("prompt",item)
        self.assertEqual(self.progress()["published"],0)
        self.assertEqual(self.put(self.q,"saved",False).status_code,200)
    def test_saved_pagination_and_rate_limit(self):
        self.login(3)
        with self.factory.begin() as db:
            extra=[self.fixture.create(db,f"extra-{i}") for i in range(3)]
        for ident in [self.q]+extra:
            self.assertEqual(self.put(ident,"saved").status_code,200)
        first=self.client.get(BASE+"/saved",params={"limit":2}).json()
        second=self.client.get(BASE+"/saved",params={"limit":2,"after":first["next_after"]}).json()
        self.assertEqual([x["id"] for x in first["items"]+second["items"]],[self.q]+extra)
        self.assertIsNone(second["next_after"])
        self.assertEqual(self.client.get(BASE+"/saved",params={"limit":11}).status_code,422)
        # Four prior writes plus 56 retries consume the 60-per-minute fixture limit.
        for _ in range(56):self.assertEqual(self.put(self.q,"saved").status_code,200)
        denied=self.put(self.q,"saved")
        self.assertEqual(denied.status_code,429)
        self.assertEqual(denied.headers["Retry-After"],"60")
    def test_candidate_deletion_cascades(self):
        self.login(3);self.put(self.q,"saved");self.put(self.q,"studied")
        with self.factory.begin() as db:db.delete(db.get(User,3))
        with self.factory() as db:
            self.assertIsNone(db.get(SavedLearningQuestion,(3,self.q)))
            self.assertIsNone(db.get(StudiedLearningQuestion,(3,self.q)))
        self.assertEqual(self.client.get(BASE+"/saved").status_code,401)

class PersonalMigrationTests(unittest.TestCase):
    def test_rehearsal(self):
        with tempfile.TemporaryDirectory(prefix="ic-learning-state-") as temp:
            url="sqlite:///"+(Path(temp)/"test.sqlite").as_posix()
            cfg=Config(str(Path(__file__).resolve().parents[1]/"alembic.ini"))
            with patch.dict("os.environ",{"IC_ENV":"test","IC_BASE_URL":"http://localhost","IC_DATABASE_URL":url,"IC_DATABASE_CA_FILE":""}):
                command.upgrade(cfg,"0007")
                engine=build_engine(Settings("test","http://localhost","",url))
                try:
                    command.upgrade(cfg,"0008")
                    self.assertIn("saved_learning_questions",inspect(engine).get_table_names())
                    self.assertIn("studied_learning_questions",inspect(engine).get_table_names())
                    with engine.begin() as c:
                        c.execute(text("INSERT INTO users (id,email,name,password_hash,role,created_at) VALUES (1,'fixture@example.invalid','Fixture','fixture','candidate',CURRENT_TIMESTAMP)"))
                        c.execute(text("INSERT INTO interview_categories (id,slug,name) VALUES (1,'fixture','Fixture')"))
                        c.execute(text("INSERT INTO learning_topics (id,category_id,slug,title,sort_order,created_at) VALUES (1,1,'root','Root',0,CURRENT_TIMESTAMP)"))
                        c.execute(text("INSERT INTO learning_questions (id,topic_id,slug,created_at) VALUES (1,1,'fixture',CURRENT_TIMESTAMP)"))
                        c.execute(text("INSERT INTO saved_learning_questions (user_id,question_id,saved_at) VALUES (1,1,CURRENT_TIMESTAMP)"))
                    with self.assertRaisesRegex(RuntimeError,"nonempty"):command.downgrade(cfg,"0007")
                    with engine.begin() as c:c.execute(text("DELETE FROM saved_learning_questions"))
                    command.downgrade(cfg,"0007")
                    self.assertNotIn("saved_learning_questions",inspect(engine).get_table_names())
                    command.upgrade(cfg,"0008")
                    with engine.connect() as c:self.assertEqual(c.execute(text("SELECT slug FROM learning_questions WHERE id=1")).scalar_one(),"fixture")
                finally:engine.dispose()
