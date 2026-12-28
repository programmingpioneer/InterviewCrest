import asyncio
import os
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from app.db.models import GuestInterview
from app.integrations.guest_agents import LocalAgents, TurnReview
from app.modules.interviews import guest
from tests import test_phase1_contract as base
from tests import test_guest_security_readiness as fx


class Stub(LocalAgents):
    def __init__(self, delay=0):
        super().__init__("fixture")
        self.delay=delay
        self.entered=threading.Event()
        self.release=threading.Event()
        self.block=False
        self.calls=0
    async def run(self,name,context,schema):
        self.calls+=1
        self.entered.set()
        if self.block:
            while not self.release.is_set():
                await asyncio.sleep(.01)
        await asyncio.sleep(self.delay)
        return TurnReview(q="How would you protect museum artifacts during transport?",
            criteria=["Conservation method","Verification step"], evidence=[], tip="Explain reasoning")


class AdaptiveDeadlineTests(unittest.TestCase):
    setUp=base.PhaseOneContract.setUp
    open=base.PhaseOneContract.open

    def interview(self,provider):
        self.fixture.app.state.guest_agents=provider
        sid=self.open(True)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid)
            state=guest.state_of(item);state["live"]=True
            item.state=guest.encoded(state);item.revision+=1
        path=fx.API+"/"+sid
        self.client.get(path)
        self.client.post(path+"/begin",json={},headers=fx.WRITE)
        return sid,path

    def answer(self,path,index=0):
        return self.client.post(path+"/answer",json={"index":index,
            "text":"I designed a museum exhibition and checked artifact conservation.",
            "capture":"voice"},headers=fx.WRITE)

    def state(self,sid):
        with self.factory() as db:return guest.state_of(db.get(GuestInterview,sid))

    def test_fast_provider_replaces_only_unserved_followup(self):
        provider=Stub(.02)
        sid,path=self.interview(provider)
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"1"}):
            result=self.answer(path)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["question"],"How would you protect museum artifacts during transport?")
        self.assertEqual(result.json()["served_up_to"],1)
        state=self.state(sid)
        self.assertEqual(state["questions"][1]["kind"],"follow-up")
        self.assertEqual(len(state["answers"]),1)
        self.assertEqual(provider.calls,1)

    def test_timeout_preserves_prewritten_and_answer(self):
        provider=Stub(.5)
        sid,path=self.interview(provider)
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"0.05"}):
            result=self.answer(path)
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotEqual(result.json()["source"],"adaptive")
        self.assertEqual(result.json()["served_up_to"],1)
        self.assertEqual(len(self.state(sid)["answers"]),1)

    def test_zero_deadline_immediate_unmodified_followup(self):
        sid,path=self.interview(Stub(.01))
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"0"}):
            result=self.answer(path)
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotEqual(result.json()["source"],"adaptive")
        self.assertEqual(result.json()["served_up_to"],1)

    def test_core_not_replaced(self):
        sid,path=self.interview(Stub())
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"0"}):
            self.answer(path)
        original=self.state(sid)["questions"][2]["text"]
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"1"}):
            result=self.answer(path,1)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["kind"],"core")
        self.assertEqual(result.json()["question"],original)

    def test_preparing_get_and_concurrent_submit_cannot_serve_or_replace(self):
        provider=Stub();provider.block=True
        sid,path=self.interview(provider)
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"2"}):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future=pool.submit(self.answer,path)
                self.assertTrue(provider.entered.wait(3))
                try:
                    state=self.state(sid)
                    self.assertEqual(len(state["answers"]),1)
                    self.assertEqual(state["served_up_to"],0)
                    pending=self.client.get(path).json()
                    self.assertTrue(pending["question_preparing"])
                    self.assertFalse(pending.get("question"))
                    self.assertEqual(self.answer(path).status_code,409)
                finally:
                    provider.release.set()
                result=future.result(5)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["source"],"adaptive")
        self.assertEqual(self.state(sid)["served_up_to"],1)

    def test_zero_deadline_can_improve_later_followup_only(self):
        provider=Stub()
        self.fixture.app.state.guest_agents=provider
        data=self.fixture.payload()
        data.update(role=2,custom_role="Museum Curator",duration_seconds=300)
        r=self.client.post(fx.API,json=data,headers=fx.WRITE)
        sid=r.json()["url"].rsplit("/",1)[-1];path=fx.API+"/"+sid
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item);state["live"]=True
            item.state=guest.encoded(state);item.revision+=1
        self.client.get(path);self.client.post(path+"/begin",json={},headers=fx.WRITE)
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"0"}):
            result=self.answer(path)
        self.assertEqual(result.status_code,200,result.text)
        self.assertNotEqual(result.json()["source"],"adaptive")
        state=self.state(sid)
        self.assertEqual(state["questions"][1]["source"],"follow-up")
        self.assertEqual(state["questions"][3]["source"],"adaptive")
        self.assertEqual(state["questions"][2]["kind"],"core")

    def test_closing_slot_never_replaced_or_prepared(self):
        provider=Stub()
        self.fixture.app.state.guest_agents=provider
        data=self.fixture.payload()
        data.update(role=2,custom_role="Museum Curator",duration_seconds=900)
        r=self.client.post(fx.API,json=data,headers=fx.WRITE)
        sid=r.json()["url"].rsplit("/",1)[-1];path=fx.API+"/"+sid
        self.client.post(path+"/begin",json={},headers=fx.WRITE)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item);state["live"]=True
            state["answers"]=[guest.skipped_answer() for _ in range(11)]
            state["served_up_to"]=11
            guest.set_turn_clock(state)
            item.state=guest.encoded(state);item.revision+=1
            closing=state["questions"][12]["text"]
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"1"}):
            result=self.answer(path,11)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["question"],closing)
        self.assertEqual(result.json()["kind"],"closing")
        self.assertNotIn("next_question_pending",self.state(sid))
        self.assertEqual(result.json()["served_up_to"],12)

    def test_worker_result_cannot_replace_served_slot(self):
        from datetime import timedelta
        from app.db.models import utcnow
        from app.modules.interviews.adaptive_turn import apply_result
        sid,path=self.interview(Stub())
        with patch.dict(os.environ,{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"0"}):
            self.answer(path)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            original=state["questions"][1].copy()
            marker=(utcnow()+timedelta(seconds=10)).isoformat()
            state["next_question_pending"]={"marker":marker,"index":1,"until":marker}
            state["answers"][0].update(review_until=marker,review_job_until=marker,review_attempts=1)
            item.state=guest.encoded(state);item.revision+=1
        self.assertFalse(apply_result(self.factory,sid,marker,1,
             {"text":"A late question?","source":"adaptive","kind":"follow-up","checks":[]},None))
        state=self.state(sid)
        self.assertEqual(state["questions"][1],original)
        self.assertEqual(state["served_up_to"],1)
        self.assertEqual(len(state["answers"]),1)
