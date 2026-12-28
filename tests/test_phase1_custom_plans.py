import asyncio
import unittest
from datetime import timedelta
from app.db.models import GuestInterview, utcnow
from app.integrations import guest_agents as ga
from app.modules.interviews import guest, custom_role
from tests import test_phase1_contract as base
from tests import test_guest_security_readiness as fx


def plan(n):
    return {"focus_label":"Conservation","role_terms":["artifact","conservation","museum","exhibition"],
            "questions":[{"text":f"How would you prepare artifact {i} for exhibition?",
                "criteria":["Names conservation steps","Explains museum verification"],
                "probe_partial":f"What would you inspect on artifact {i} first?",
                "probe_strong":f"How would you verify conservation outcome {i}?"} for i in range(n)]}


class PlanAgent(ga.LocalAgents):
    cloud_plan_enabled=True
    def __init__(self, invalid=False):
        super().__init__("fixture");self.invalid=invalid;self.calls=0
    async def run(self,name,context,schema):
        self.calls+=1
        if self.invalid:return None
        return schema.model_validate(plan(context["num_questions"]))


class PlanWorkerTests(unittest.TestCase):
    setUp=base.PhaseOneContract.setUp
    open=base.PhaseOneContract.open

    def setup_pending(self,agent, duration=300):
        self.fixture.app.state.guest_agents=agent
        data=self.fixture.payload()
        data.update(role=2,custom_role="Museum Curator",interview_context="Artifact conservation",
                    duration_seconds=duration,live=True,cloud_consent=True)
        response=self.client.post(fx.API,json=data,headers=fx.WRITE)
        self.assertEqual(response.status_code,201,response.text)
        self.assertEqual(response.json()["plan_status"],"pending")
        sid=response.json()["url"].rsplit("/",1)[-1]
        self.assertEqual(agent.calls,0)
        return sid,data

    def get_state(self,sid):
        with self.factory() as db:return guest.state_of(db.get(GuestInterview,sid))

    def test_cloud_requires_candidate_text_consent(self):
        provider=PlanAgent()
        self.fixture.app.state.guest_agents=provider
        data=self.fixture.payload()
        data.update(role=2,custom_role="Museum Curator",live=True)
        response=self.client.post(fx.API,json=data,headers=fx.WRITE)
        self.assertEqual(response.status_code,201,response.text)
        sid=response.json()["url"].rsplit("/",1)[-1]
        self.assertFalse(self.get_state(sid)["live"])
        self.assertEqual(provider.calls,0)
        self.assertIn("cloud_consent",self.client.get("/guest/setup").text)

    def test_plan_pending_then_worker_ready(self):
        from app.modules.interviews.plan_worker import process_pending_plans
        provider=PlanAgent()
        sid,data=self.setup_pending(provider)
        self.assertEqual(self.client.get(fx.API+"/"+sid).json()["plan_status"],"pending")
        asyncio.run(process_pending_plans(self.factory,provider))
        state=self.get_state(sid)
        self.assertEqual(state["plan_status"],"ready")
        self.assertEqual(len(state["questions"]),6)
        self.assertEqual(state["questions"][0]["source"],"adaptive")
        self.assertFalse(state["plan_fallback"])
        self.assertEqual(provider.calls,1)
        self.assertEqual(self.client.post(fx.API,json=data,headers=fx.WRITE).status_code,200)

    def test_invalid_and_expired_lease_fallback(self):
        from app.modules.interviews.plan_worker import process_pending_plans
        provider=PlanAgent(True)
        sid,_=self.setup_pending(provider)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            state["plan_job"].update(status="processing",attempts=1,
                lease_until=(utcnow()-timedelta(seconds=1)).isoformat())
            item.state=guest.encoded(state);item.revision+=1
        asyncio.run(process_pending_plans(self.factory,provider))
        state=self.get_state(sid)
        self.assertEqual(state["plan_status"],"ready")
        self.assertTrue(state["plan_fallback"])
        self.assertEqual(len(state["questions"]),6)

    def test_deadline_exhausted_does_not_call_provider(self):
        from app.modules.interviews.plan_worker import process_pending_plans
        provider=PlanAgent()
        sid,_=self.setup_pending(provider)
        with self.factory.begin() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            state["plan_job"]["deadline"]=(utcnow()-timedelta(seconds=1)).isoformat()
            item.state=guest.encoded(state);item.revision+=1
        asyncio.run(process_pending_plans(self.factory,provider))
        self.assertEqual(provider.calls,0)
        self.assertTrue(self.get_state(sid)["plan_fallback"])


class CustomPlanTests(unittest.IsolatedAsyncioTestCase):
    async def test_counts_and_no_calibrated_scoring(self):
        for seconds,n,total in [(60,2,3),(300,3,6),(900,7,14)]:
            provider=PlanAgent()
            questions=await custom_role.custom_questions_llm(provider,"Museum Curator","entry","technical",seconds,"Artifact care")
            self.assertEqual(len(questions),total)
            self.assertTrue(questions[0]["checks"])
            if total==14:self.assertEqual([q["kind"] for q in questions[-2:]],["closing","closing"])

    async def test_unsafe_and_duplicate_plan_rejected(self):
        val=plan(3);val["questions"][0]["text"]="What password would you use?"
        self.assertFalse(custom_role._custom_plan_is_safe(ga.CustomPlan.model_validate(val),"Museum Curator","Artifact care"))
        val=plan(3);val["questions"][1]["text"]=val["questions"][0]["text"]
        self.assertFalse(custom_role._custom_plan_is_safe(ga.CustomPlan.model_validate(val),"Museum Curator","Artifact care"))
