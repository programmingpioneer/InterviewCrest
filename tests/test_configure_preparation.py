"""Configure preparation status is private, read-only and never serves a question."""
import asyncio
import unittest
from app.db.models import GuestInterview, utcnow
from app.modules.interviews import guest
from tests import test_phase1_custom_plans as plans
from tests import test_guest_security_readiness as fx
from datetime import timedelta


class ConfigurePreparationTests(unittest.TestCase):
    setUp = plans.PlanWorkerTests.setUp
    setup_pending = plans.PlanWorkerTests.setup_pending
    get_state = plans.PlanWorkerTests.get_state

    def test_prepare_pending_to_ready_without_serving_question(self):
        agent = plans.PlanAgent()
        sid, payload = self.setup_pending(agent)
        path = fx.API + "/" + sid + "/preparation"
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["preparation"]["status"], "pending")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("Artifact conservation", response.text)
        self.assertNotIn("questions", response.json())
        self.assertEqual(self.fixture.outsider.get(path).status_code, 404)
        self.assertEqual(agent.calls, 0)
        from app.modules.interviews.plan_worker import process_pending_plans
        asyncio.run(process_pending_plans(self.factory, agent))
        result = self.client.get(path).json()
        self.assertEqual(result["preparation"]["status"], "ready")
        self.assertEqual(result["preparation"]["question_count"], 6)
        self.assertFalse(result["fallback"])
        self.assertEqual(result["url"], "/guest/studio/" + sid)
        self.assertEqual(self.get_state(sid).get("served_up_to", -1), -1)
        self.assertEqual(agent.calls, 1)

    def test_prepare_deadline_finalizes_reference_fallback_without_provider(self):
        agent = plans.PlanAgent()
        sid, payload = self.setup_pending(agent)
        with self.factory.begin() as db:
            item = db.get(GuestInterview, sid)
            state = guest.state_of(item)
            state["plan_job"]["deadline"] = (utcnow() - timedelta(seconds=1)).isoformat()
            item.state = guest.encoded(state)
            item.revision += 1
        result = self.client.get(fx.API + "/" + sid + "/preparation").json()
        self.assertEqual(result["preparation"]["status"], "ready")
        self.assertTrue(result["fallback"])
        self.assertEqual(result["preparation"]["question_count"], 6)
        self.assertEqual(agent.calls, 0)
        self.assertEqual(self.get_state(sid).get("served_up_to", -1), -1)

    def test_corrupt_ready_count_and_stale_pending_receipt_never_admit_room(self):
        agent = plans.PlanAgent()
        sid, _ = self.setup_pending(agent)
        path = fx.API + "/" + sid + "/preparation"
        with self.factory.begin() as db:
            item = db.get(GuestInterview, sid)
            state = guest.state_of(item)
            state["interview_blueprint"]["status"] = "ready"
            item.state = guest.encoded(state)
            item.revision += 1
        pending = self.client.get(path)
        self.assertEqual(pending.status_code, 200)
        self.assertEqual(pending.json()["preparation"]["status"], "pending")
        from app.modules.interviews.plan_worker import process_pending_plans
        asyncio.run(process_pending_plans(self.factory, agent))
        with self.factory.begin() as db:
            item = db.get(GuestInterview, sid)
            state = guest.state_of(item)
            state["questions"] = state["questions"][:3]
            state["interview_blueprint"]["question_count"] = 3
            item.state = guest.encoded(state)
            item.revision += 1
        self.assertEqual(self.client.get(path).status_code, 409)

    def test_generation_uses_server_validated_role_focus_and_context(self):
        class CapturingAgent(plans.PlanAgent):
            async def run(self, name, context, schema):
                self.received = (name, context)
                return await super().run(name, context, schema)
        agent = CapturingAgent()
        self.fixture.app.state.guest_agents = agent
        options = self.client.post(fx.API + "/focus-options", headers=fx.WRITE,
            json={"role": 2, "custom_role": "Museum Curator", "article": ""}).json()
        focus = options["options"][0]
        payload = self.fixture.payload()
        payload.update(role=2, custom_role="Museum Curator", interview_context="Artifact conservation",
                       duration_seconds=300, live=True, cloud_consent=True,
                       focus=focus["family"], focus_tracks=[focus["id"]])
        response = self.client.post(fx.API, json=payload, headers=fx.WRITE)
        self.assertEqual(response.status_code, 201)
        sid = response.json()["url"].rsplit("/", 1)[-1]
        from app.modules.interviews.plan_worker import process_pending_plans
        asyncio.run(process_pending_plans(self.factory, agent))
        name, context = agent.received
        self.assertEqual(name, "generate_custom")
        self.assertEqual(context["role"], "Museum Curator")
        self.assertEqual(context["focus"], focus["label"])
        self.assertEqual(context["candidate_context"], "Artifact conservation")
        self.assertEqual(context["num_questions"], 3)
        self.assertEqual(self.get_state(sid)["interview_blueprint"]["instructions"]["context"], "Artifact conservation")
