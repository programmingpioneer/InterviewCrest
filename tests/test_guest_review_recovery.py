"""Persisted review lease recovery: exercise actual guest API and disposable DB."""
import asyncio
import copy
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base, Category, GuestInterview, InterviewSession, User, utcnow
from app.modules.interviews import guest
from app.modules.interviews.guest_routes import enrich_saved_turn, recover_pending_reviews, review_lease

ORIGIN="https://testserver"
HEADERS={"Origin":ORIGIN}
MUTABLE_KEYS=("review_until","review_job_until","review_attempts")

class Provider:
    timeout=1
    def __init__(self, result=True, partial=False):
        self.calls=0; self.result=result; self.partial=partial
    async def improve_turn(self,state,index):
        self.calls+=1
        await asyncio.sleep(0)
        if self.partial:
            state["answers"][index]["text"]="provider changed answer"
            state["answers"][index]["coverage"]=None
            state["answers"][index]["review_source"]="llm"
            state["answers"][index]["improvement"]="provider partial change"
            state["answers"][index]["clarity"]={"evidence":"","feedback":"partial"}
            raise RuntimeError("simulated transport failure")
        if self.result:
            state["answers"][index]["clarity"]={"evidence":"I compared","feedback":"Describe the comparison."}
        return self.result

class GuestReviewRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"qa.sqlite"
        engine=create_engine("sqlite:///"+self.path.as_posix())
        Base.metadata.create_all(engine);engine.dispose()
        self.app=create_connected_app(self.path,ORIGIN)
        self.app.state.guest_agents=None
        self.factory=self.app.state.session_factory
        self.addCleanup(self.app.state.engine.dispose)
        with self.factory.begin() as db:
            db.add(Category(id=1,slug="data-analyst",name="Data Analyst"))
        self.client=TestClient(self.app,base_url=ORIGIN)
        self.addCleanup(self.client.close)
        self.assertEqual(self.client.get("/guest/setup?role=1").status_code,200)
        response=self.client.post("/api/v1/guest-interviews",headers=HEADERS,json={
            "attempt":str(uuid4()),"role":1,"level":"entry","focus":"balanced","article":"",
            "live":False,"duration_seconds":300})
        self.assertEqual(response.status_code,201,response.text)
        self.identifier=response.json()["url"].rsplit("/",1)[-1]
        self.endpoint="/api/v1/guest-interviews/"+self.identifier
        self.assertEqual(self.client.post(self.endpoint+"/begin",headers=HEADERS,json={}).status_code,200)
        self.assertEqual(self.client.post(self.endpoint+"/answer",headers=HEADERS,json={
            "index":0,"text":"I compared every record and verified the total.","capture":"voice"}).status_code,200)
        self.original=copy.deepcopy(self.read()[0]["answers"][0])
    def read(self):
        with self.factory() as db:
            item=db.get(GuestInterview,self.identifier)
            return guest.state_of(item),item.pending_until
    def set_job(self,lease,deadline,attempt=1,*,no_index=False):
        with self.factory.begin() as db:
            item=db.get(GuestInterview,self.identifier)
            state=guest.state_of(item);state["live"]=True
            state["answers"][0].update(review_until=lease,review_job_until=deadline,review_attempts=attempt)
            item.state=guest.encoded(state)
            item.pending_until=None if no_index else guest.parse_review_time(deadline) if hasattr(guest,"parse_review_time") else self._parse(deadline)
            item.revision+=1
        return self.read()[0]
    @staticmethod
    def _parse(value):
        from datetime import datetime
        try:return datetime.fromisoformat(value)
        except (ValueError,TypeError):return None
    @staticmethod
    def at(seconds):
        return (utcnow()+timedelta(seconds=seconds)).isoformat()
    def assert_fallback(self):
        state,pending=self.read();row=state["answers"][0]
        for key in MUTABLE_KEYS:self.assertNotIn(key,row)
        self.assertIsNone(pending)
        self.assertEqual(row["text"],self.original["text"])
        self.assertEqual(row["coverage"],self.original["coverage"])
        self.assertEqual(row["review_source"],self.original["review_source"])
        self.assertEqual(row["improvement"],self.original["improvement"])
        self.assertIsNone(row["clarity"])
        self.assertFalse(self.client.get(self.endpoint).json()["waiting"])
        self.assertEqual(self.client.get(self.endpoint).json()["reviewing"],0)

    def test_expired_overall_deadline_is_cleaned(self):
        self.set_job(self.at(50),self.at(-20))
        p=Provider()
        asyncio.run(recover_pending_reviews(self.factory,p))
        self.assertEqual(p.calls,0)
        self.assert_fallback()

    def test_expired_deadline_rejects_old_worker_even_with_live_lease(self):
        marker=self.at(50)
        self.set_job(marker,self.at(-20))
        self.assertFalse(guest.merge_review(self.factory,self.identifier,0,marker,
                         {"clarity":{"evidence":"","feedback":"stale worker"}}))
        asyncio.run(recover_pending_reviews(self.factory,Provider()))
        self.assert_fallback()

    def test_exception_on_final_attempt_cannot_merge_mutation(self):
        marker=self.at(40)
        state=self.set_job(marker,self.at(90),attempt=3)
        p=Provider(partial=True)
        asyncio.run(enrich_saved_turn(self.factory,p,self.identifier,marker,state,0))
        self.assertEqual(p.calls,1)
        self.assert_fallback()

    def test_lost_index_with_expired_job_is_cleaned(self):
        self.set_job(self.at(-60),self.at(-20),no_index=True)
        p=Provider();asyncio.run(recover_pending_reviews(self.factory,p))
        self.assertEqual(p.calls,0)
        self.assert_fallback()

    def test_no_configured_model_after_restart_falls_back(self):
        self.set_job(self.at(-3),self.at(90))
        asyncio.run(recover_pending_reviews(self.factory,None))
        self.assert_fallback()

    def test_capped_expired_lease_falls_back_without_extra_inference(self):
        self.set_job(self.at(-10),self.at(90),attempt=3)
        p=Provider();asyncio.run(recover_pending_reviews(self.factory,p))
        self.assertEqual(p.calls,0);self.assert_fallback()

    def test_two_recovery_scanners_share_one_lease(self):
        self.set_job(self.at(-3),self.at(90))
        p=Provider()
        async def scan():
            await asyncio.gather(recover_pending_reviews(self.factory,p),recover_pending_reviews(self.factory,p))
        asyncio.run(scan())
        self.assertEqual(p.calls,1)
        state,pending=self.read()
        self.assertEqual(state["answers"][0]["clarity"]["feedback"],"Describe the comparison.")
        self.assertEqual(state["answers"][0]["coverage"],self.original["coverage"])
        self.assertIsNone(pending)

    def test_invalid_persisted_metadata_cannot_block_recovery(self):
        self.set_job("bad lease","bad deadline",no_index=True)
        p=Provider();asyncio.run(recover_pending_reviews(self.factory,p))
        self.assertEqual(p.calls,0);self.assert_fallback()

    def test_transport_failure_retries_with_new_marker_rejecting_old_result(self):
        marker=self.at(40)
        state=self.set_job(marker,self.at(90))
        p=Provider(result=False);asyncio.run(enrich_saved_turn(self.factory,p,self.identifier,marker,state,0))
        row=self.read()[0]["answers"][0]
        self.assertEqual(row["review_status"],"retry")
        self.assertEqual(row["review_attempts"],1)
        self.assertNotEqual(row["review_until"],marker)
        self.assertEqual(row["coverage"],self.original["coverage"])
        self.assertFalse(guest.merge_review(self.factory,self.identifier,0,marker,
                         {"clarity":{"evidence":"","feedback":"late old result"}}))
        with self.factory.begin() as db:
            item=db.get(GuestInterview,self.identifier);state=guest.state_of(item)
            state["answers"][0]["review_until"]=self.at(-1)
            item.state=guest.encoded(state);item.revision+=1
        p=Provider()
        asyncio.run(recover_pending_reviews(self.factory,p))
        self.assertEqual(p.calls,1)
        row=self.read()[0]["answers"][0]
        self.assertEqual(row["review_status"],"complete")
        self.assertEqual(row["coverage"],self.original["coverage"])
        self.assertEqual(row["clarity"]["feedback"],"Describe the comparison.")

    def test_reference_score_cannot_be_replaced_by_worker(self):
        marker=self.at(40)
        self.set_job(marker,self.at(90))
        self.assertTrue(guest.merge_review(self.factory,self.identifier,0,marker,
            {"review_source":"llm","coverage":{"total":1,"matched":1,"score":100},
             "clarity":{"evidence":"","feedback":"Describe the result."}}))
        row=self.read()[0]["answers"][0]
        self.assertEqual(row["review_source"],self.original["review_source"])
        self.assertEqual(row["coverage"],self.original["coverage"])
        self.assertEqual(row["clarity"]["feedback"],"Describe the result.")

    def test_lease_is_capped_by_overall_deadline(self):
        deadline=utcnow()+timedelta(seconds=1)
        self.assertEqual(guest.parse_review_time(review_lease(Provider(),deadline)),deadline)

    def seed_guest(self, db, *, expired, claimed=None):
        row_id=uuid4().hex
        db.add(GuestInterview(id=row_id,owner_digest="qa",category_id=1,
            expires_at=utcnow()+timedelta(seconds=-5 if expired else 90),
            claimed_session_id=claimed,revision=0,state=guest.encoded({"answers":[]})))
        return row_id

    def test_bounded_retention_purge_preserves_fresh_and_claimed(self):
        with self.factory.begin() as db:
            account=User(email="retention@example.com",name="Retention QA",password_hash="unused")
            db.add(account);db.flush()
            saved=InterviewSession(user_id=account.id,category_id=1,status="completed",level="entry",language="en")
            db.add(saved);db.flush()
            old_a=self.seed_guest(db,expired=True)
            old_b=self.seed_guest(db,expired=True)
            fresh=self.seed_guest(db,expired=False)
            claimed=self.seed_guest(db,expired=True,claimed=saved.id)
        with self.factory.begin() as db:
            self.assertEqual(guest.purge_expired(db,utcnow(),limit=1),1)
        with self.factory.begin() as db:
            self.assertEqual(sum(db.get(GuestInterview,i) is not None for i in (old_a,old_b)),1)
            self.assertEqual(guest.purge_expired(db,utcnow(),limit=1),1)
        with self.factory() as db:
            self.assertIsNone(db.get(GuestInterview,old_a));self.assertIsNone(db.get(GuestInterview,old_b))
            self.assertIsNotNone(db.get(GuestInterview,fresh));self.assertIsNotNone(db.get(GuestInterview,claimed))

    def test_restart_lifespan_without_model_purges_and_recovers(self):
        import time
        self.set_job(self.at(-3),self.at(90))
        with self.factory.begin() as db:
            expired=self.seed_guest(db,expired=True)
        # Construct a fresh application on the same disposable DB; no new
        # interview start is used to trigger cleanup.
        restarted=create_connected_app(self.path,ORIGIN)
        restarted.state.guest_agents=None
        self.addCleanup(restarted.state.engine.dispose)
        with TestClient(restarted,base_url=ORIGIN) as client:
            self.assertEqual(client.get("/").status_code,200)
            until=time.monotonic()+3
            while time.monotonic()<until:
                with self.factory() as db:
                    deleted=db.get(GuestInterview,expired) is None
                if deleted and self.read()[0]["answers"][0].get("review_status")=="fallback": break
                time.sleep(.05)
            else:self.fail("Startup cleanup and fallback did not run")
        self.assert_fallback()


if __name__=="__main__":unittest.main()
