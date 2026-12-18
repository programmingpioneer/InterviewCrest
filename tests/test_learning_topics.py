import unittest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from app.core.config import Settings
from app.db.session import build_engine,build_session_factory
from app.db.models import Base,Category,LearningTopic
from app.modules.learning.topics import create_topic,list_children

class TopicTests(unittest.TestCase):
    def setUp(self):
        self.engine=build_engine(Settings("test","http://localhost","","sqlite:///:memory:"))
        Base.metadata.create_all(self.engine)
        self.factory=build_session_factory(self.engine)
        with self.factory.begin() as db:
            db.add_all([Category(id=1,slug="engineering",name="Engineering"),Category(id=2,slug="hr",name="HR")])
    def tearDown(self):self.engine.dispose()
    def add(self,db,slug,category=1,parent=None,order=0):
        return create_topic(db,{"category_id":category,"parent_id":parent,"slug":slug,"title":slug,"sort_order":order})
    def test_depth_and_category_boundary(self):
        with self.factory.begin() as db:
            root=self.add(db,"root")
            child=self.add(db,"child",parent=root.id)
            third=self.add(db,"third",parent=child.id)
            fourth=self.add(db,"fourth",parent=third.id)
            with self.assertRaises(ValueError):self.add(db,"fifth",parent=fourth.id)
            with self.assertRaises(LookupError):self.add(db,"cross",category=2,parent=root.id)
            with self.assertRaises(LookupError):self.add(db,"missing",category=99)
    def test_unique_category_slug(self):
        with self.factory.begin() as db:
            self.add(db,"same");self.add(db,"same",category=2)
        with self.assertRaises(IntegrityError),self.factory.begin() as db:self.add(db,"same")
    def test_database_cross_category_and_service_self_reference(self):
        with self.factory.begin() as db:
            root=self.add(db,"root").id
        with self.assertRaises(IntegrityError),self.factory.begin() as db:
            db.add(LearningTopic(category_id=2,parent_id=root,slug="cross",title="Cross"))
        with self.factory.begin() as db:
            db.execute(text("UPDATE learning_topics SET parent_id=id WHERE id=:id"),{"id":root})
            with self.assertRaises(ValueError):self.add(db,"child-of-corrupt-self",parent=root)
            with self.assertRaises(ValueError):create_topic(db,{"id":100,"category_id":1,"parent_id":100,"slug":"self","title":"Self"})
    def test_restrict_parent_deletion(self):
        with self.factory.begin() as db:
            root=self.add(db,"root").id;self.add(db,"child",parent=root)
        with self.assertRaises(IntegrityError),self.factory.begin() as db:db.delete(db.get(LearningTopic,root))
    def test_pagination_and_order(self):
        with self.factory.begin() as db:
            root=self.add(db,"root").id
            self.add(db,"last",parent=root,order=9)
            self.add(db,"first",parent=root,order=1)
            self.add(db,"second",parent=root,order=1)
            self.add(db,"unrelated",category=2)
            page,cursor=list_children(db,1,root,limit=2)
            self.assertEqual([t.slug for t in page],["first","second"])
            page,cursor=list_children(db,1,root,limit=2,after=cursor)
            self.assertEqual([t.slug for t in page],["last"]);self.assertIsNone(cursor)
            with self.assertRaises(ValueError):list_children(db,1,limit=101)
            with self.assertRaises(LookupError):list_children(db,2,root)
    def test_existing_cycle_detected(self):
        with self.factory.begin() as db:
            a=self.add(db,"a").id;b=self.add(db,"b",parent=a).id
            db.execute(text("UPDATE learning_topics SET parent_id=:b WHERE id=:a"),{"a":a,"b":b})
            with self.assertRaises(ValueError):self.add(db,"c",parent=a)
    def test_validation(self):
        with self.factory.begin() as db:
            for slug in ("../bad","A","a--b",""):
                with self.assertRaises(ValueError):self.add(db,slug)
            with self.assertRaises(ValueError):self.add(db,"negative",order=-1)

if __name__=="__main__":unittest.main()
