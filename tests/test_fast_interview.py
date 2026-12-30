"""Fast interviews save answers immediately and queue cloud review only at completion."""
import asyncio
import unittest
from datetime import timedelta
from unittest.mock import patch
from app.db.models import GuestInterview, utcnow
from app.integrations.guest_agents import LocalAgents
from app.modules.interviews import guest
from app.modules.interviews.guest_routes import recover_pending_reviews
from tests import test_phase1_contract as base
from tests import test_guest_security_readiness as fx


class SlowReview(LocalAgents):
    def __init__(self):
        super().__init__("fixture")
        self.calls = []

    async def improve_turn(self, state, index):
        self.calls.append((index, state["finished"]))
        await asyncio.sleep(0.05)
        state["answers"][index]["clarity"] = {"evidence": "I checked", "feedback": "Explain the result."}
        return True


class FastInterviewTests(unittest.TestCase):
    setUp = base.PhaseOneContract.setUp

    def start(self, *, cloud=False, consent=False, duration=60):
        self.agent = SlowReview()
        if cloud:
            self.agent.cloud_plan_enabled = True
        self.fixture.app.state.guest_agents = self.agent
        payload = self.fixture.payload()
        payload.update(role=1, live=True, cloud_consent=consent, duration_seconds=duration, fast_interview=True)
        result = self.client.post(fx.API, json=payload, headers=fx.WRITE)
        self.assertEqual(result.status_code, 201, result.text)
        self.sid = result.json()["url"].split("/")[-1]
        self.path = fx.API + "/" + self.sid
        self.assertEqual(self.client.post(self.path + "/begin", json={}, headers=fx.WRITE).status_code, 200)
        return payload

    def state(self):
        with self.factory() as db:
            item = db.get(GuestInterview, self.sid)
            return guest.state_of(item), item.pending_until

    def answer(self, index):
        return self.client.post(self.path + "/answer", headers=fx.WRITE,
            json={"index":index, "text":"I checked the records and verified the result.", "capture":"voice"})

    def recover(self):
        asyncio.run(recover_pending_reviews(self.factory, self.agent, repair_orphans=False))

    def test_answer_returns_current_saved_question_without_provider_then_finish_queues(self):
        payload = self.start()
        changed = dict(payload, fast_interview=False)
        self.assertEqual(self.client.post(fx.API, json=changed, headers=fx.WRITE).status_code,409)
        result = self.answer(0)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["answered"],1)
        self.assertEqual(result.json()["served_up_to"],1)
        self.assertEqual(self.agent.calls,[])
        state,pending=self.state()
        self.assertEqual(len(state["answers"]),1)
        self.assertEqual(result.json()["question"],state["questions"][1]["text"])
        self.assertIsNone(pending)
        self.assertEqual(self.answer(0).status_code,200)
        self.recover()
        self.assertEqual(self.agent.calls,[])
        self.assertEqual(len(self.state()[0]["answers"]),1)
        finished=self.client.post(self.path+"/finish",headers=fx.WRITE,json={})
        self.assertEqual(finished.status_code,200)
        self.assertEqual(self.agent.calls,[])
        state,pending=self.state()
        self.assertTrue(state["finished"])
        self.assertIsNotNone(pending)
        self.assertTrue(self.client.get(self.path).json()["waiting"])
        marker=state["answers"][0]["review_until"]
        self.client.post(self.path+"/finish",headers=fx.WRITE,json={})
        self.assertEqual(self.state()[0]["answers"][0]["review_until"],marker)
        self.recover()
        self.assertEqual(self.agent.calls,[(0,True)])
        state,pending=self.state()
        self.assertEqual(state["answers"][0]["review_status"],"complete")
        self.assertEqual(state["answers"][0]["clarity"]["feedback"],"Explain the result.")
        self.assertIsNone(pending)
        self.assertFalse(self.client.get(self.path).json()["waiting"])
        self.recover()
        self.assertEqual(len(self.agent.calls),1)

    def test_automatic_finish_persists_all_jobs_no_inline_calls(self):
        self.start()
        for index in range(3):
            result=self.answer(index)
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(self.agent.calls,[])
        self.assertTrue(result.json()["finished"])
        self.assertTrue(result.json()["waiting"])
        self.assertEqual(result.json()["reviewing"],3)
        self.recover()
        self.assertEqual(self.agent.calls,[(0,True),(1,True),(2,True)])
        self.assertFalse(self.client.get(self.path).json()["waiting"])

    def test_final_skip_queues_only_spoken_answers(self):
        self.start()
        self.assertEqual(self.answer(0).status_code,200)
        self.assertEqual(self.answer(1).status_code,200)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,self.sid)
            state=guest.state_of(item)
            state["answer_wait_deadline"]=(utcnow()-timedelta(seconds=1)).isoformat()
            item.state=guest.encoded(state)
            item.revision+=1
        result=self.client.post(self.path+"/skip",headers=fx.WRITE,json={"index":2})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["reviewing"],2)
        self.assertEqual(self.agent.calls,[])
        self.recover()
        self.assertEqual(self.agent.calls,[(0,True),(1,True)])

    def test_cloud_without_consent_and_empty_cancel_do_not_queue(self):
        self.start(cloud=True,consent=False)
        self.assertEqual(self.answer(0).status_code,200)
        self.client.post(self.path+"/finish",headers=fx.WRITE,json={})
        self.recover()
        self.assertEqual(self.agent.calls,[])
        self.assertIsNone(self.state()[1])
        self.start()
        result=self.client.post(self.path+"/finish",headers=fx.WRITE,json={})
        self.assertTrue(result.json()["cancelled"])
        self.recover()
        self.assertEqual(self.agent.calls,[])

    def test_custom_prepared_followup_never_waits_for_review(self):
        self.agent = SlowReview()
        self.fixture.app.state.guest_agents = self.agent
        data = self.fixture.payload()
        data.update(role=2, custom_role="Museum Curator", duration_seconds=300,
                    live=True, fast_interview=True)
        response = self.client.post(fx.API, json=data, headers=fx.WRITE)
        self.assertEqual(response.status_code,201,response.text)
        self.sid=response.json()["url"].split("/")[-1]
        self.path=fx.API+"/"+self.sid
        self.client.post(self.path+"/begin",headers=fx.WRITE,json={})
        with patch.dict("os.environ",{"IC_ADAPTIVE_FOLLOWUP_DEADLINE_SECONDS":"8"}):
            result=self.answer(0)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["kind"],"follow-up")
        self.assertEqual(result.json()["served_up_to"],1)
        self.assertFalse(result.json().get("question_preparing",False))
        self.assertEqual(self.agent.calls,[])
        state,_=self.state()
        self.assertEqual(result.json()["question"],state["questions"][1]["text"])
        self.assertIsNone(guest.score_for(state)["value"])

    def test_revoked_session_grant_cleans_queued_work_without_provider(self):
        self.start()
        self.assertEqual(self.answer(0).status_code,200)
        self.assertEqual(self.client.post(self.path+"/finish",headers=fx.WRITE,json={}).status_code,200)
        class RevokedGate:
            def requires_agent(self, agent): return True
            def valid_grant(self, state, identifier): return False
        asyncio.run(recover_pending_reviews(self.factory,self.agent,repair_orphans=False,gate=RevokedGate()))
        self.assertEqual(self.agent.calls,[])
        self.assertEqual(self.state()[0]["answers"][0]["review_status"],"fallback")
        self.assertIsNone(self.state()[1])
