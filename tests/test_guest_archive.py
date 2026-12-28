import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base, Category, User, InterviewSession, GuestInterview, utcnow
from app.modules.auth.service import issue_session
from tests.test_guest_progress import state

class ArchiveTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/"archive.sqlite"
        engine=create_engine("sqlite:///"+path.as_posix()); Base.metadata.create_all(engine); engine.dispose()
        self.app=create_connected_app(path,"https://testserver"); self.addCleanup(self.app.state.engine.dispose)
        self.client=TestClient(self.app,base_url="https://testserver"); self.addCleanup(self.client.close)
        with self.app.state.session_factory.begin() as db:
            db.add_all([Category(id=1,slug="backend-developer",name="Backend Developer"),Category(id=2,slug="data-analyst",name="Data Analyst")])
            owner=User(name="Archive QA",email="archive@example.com",password_hash="unused",verified_at=utcnow())
            other=User(name="Other QA",email="other@example.com",password_hash="unused",verified_at=utcnow())
            db.add_all([owner,other]);db.flush()
            self.token=issue_session(db,owner)
            for i,(person,role,score,duration,empty) in enumerate([(owner,1,0,60,False),(owner,1,1,60,False),(owner,2,1,300,False),(owner,1,0,900,True),(other,2,1,900,False)],1):
                s=state(score);s["duration_seconds"]=duration
                if role==2:s["role"]="Data Analyst"
                if empty:s["answers"]=[]
                else:s["answers"][0].update(capture="voice",duration=5000,lighting="moderate")
                dt=datetime(2026,12,20)+timedelta(days=i)
                ss=InterviewSession(user_id=person.id,category_id=role,status="completed",level="entry",language="en",created_at=dt)
                db.add(ss);db.flush();db.add(GuestInterview(id=f"{i:032x}",owner_digest="a"*64,category_id=role,created_at=dt,expires_at=utcnow()+timedelta(days=2),claimed_session_id=ss.id,state=json.dumps(s)))
    def test_archive_owner_and_real_cards(self):
        self.assertEqual(self.client.get("/guest/history",follow_redirects=False).status_code,303)
        self.client.cookies.set("ic_session",self.token)
        page=self.client.get("/guest/history");self.assertEqual(page.status_code,200)
        html=page.text
        self.assertIn('id="history-archive"',html)
        self.assertIn("Interview History &amp; Session Archive",html)
        self.assertEqual(html.count("data-history-row "),4)
        for n in range(1,5):
            self.assertIn(f'/guest/score/{n:032x}',html)
            self.assertIn(f'/guest/report/{n:032x}',html)
        self.assertNotIn(f"{5:032x}",html)
        self.assertIn('data-archive-score="0"',html)
        self.assertIn('data-archive-score="na"',html)
        self.assertIn('data-filter="full"',html)
        self.assertIn('data-filter="quick"',html)
        self.assertIn('data-filter="drill"',html)
        self.assertIn('id="account-history-search"',html)
        self.assertNotIn("Amina Tariq",html)
        self.assertNotIn("91% Lock",html)
        self.assertIn("no face tracking",html.lower())
        self.assertEqual(page.headers["cache-control"],"no-store")
    def test_archive_chart_has_matching_plan_only(self):
        self.client.cookies.set("ic_session",self.token)
        html=self.client.get("/guest/history").text
        self.assertIn('id="archive-trajectory"',html)
        chart=html.split('id="archive-trajectory"',1)[1].split("</svg>",1)[0]
        self.assertIn("0 / 100",chart)
        self.assertIn("100 / 100",chart)
        self.assertNotIn("Data Analyst",chart)
        self.assertNotIn("Dec 23",chart)
        self.assertIn('data-archive-growth="+100"',html)

if __name__=="__main__":unittest.main()
