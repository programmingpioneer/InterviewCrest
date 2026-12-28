"""Backwards-compatible guest snapshot and durable question presentation."""
import unittest
from uuid import uuid4
from app.db.models import Category, GuestInterview
from app.modules.interviews import guest
from tests import test_guest_security_readiness as fx


class PhaseOneContract(unittest.TestCase):
    def setUp(self):
        self.fixture = fx.GuestSecurityReadiness()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.factory = self.fixture.app.state.session_factory
        self.client = self.fixture.owner
        self.client.get("/guest/setup")
        with self.factory.begin() as db:
            db.add(Category(id=2, slug="general-hr", name="General Interview"))

    def open(self, custom=False):
        data = self.fixture.payload()
        if custom:
            data.update(role=2, custom_role="Museum Curator", interview_context="Artifact care")
        result = self.client.post(fx.API, json=data, headers=fx.WRITE)
        self.assertEqual(result.status_code, 201, result.text)
        return result.json()["url"].rsplit("/", 1)[-1]

    def test_ready_snapshot_remains_backward_compatible_for_both_role_types(self):
        for custom in (False, True):
            with self.subTest(custom=custom):
                sid = self.open(custom)
                with self.factory() as db:
                    state = guest.state_of(db.get(GuestInterview, sid))
                    question = state["questions"][0]
                result = self.client.get(fx.API + "/" + sid)
                self.assertEqual(result.status_code, 200, result.text)
                p = result.json()
                self.assertEqual(p["answered"], 0)
                self.assertEqual(p["total"], len(state["questions"]))
                self.assertEqual(p["question"], question["text"])
                self.assertEqual(p["source"], question["source"])
                self.assertEqual(p["kind"], question.get("kind", "core"))
                self.assertFalse(p["finished"])
                self.assertFalse(p["waiting"])
                self.assertEqual(p["plan_status"], "ready")
                self.assertIs(p["fallback"], False)
                self.assertEqual(p["served_up_to"], 0)
                self.assertEqual(len(p["questions"]), len(state["questions"]))
                self.assertEqual(p["questions"][0]["text"], p["question"])
                self.assertNotIn("checks", p["questions"][0])

    def test_get_and_answer_lock_returned_question_atomically(self):
        sid = self.open(True)
        path = fx.API + "/" + sid
        self.client.get(path)
        before = self.client.post(path + "/begin", json={}, headers=fx.WRITE)
        self.assertEqual(before.status_code, 200)
        result = self.client.post(path + "/answer", json={"index":0,"text":"I checked artifact condition before transfer.","capture":"voice"}, headers=fx.WRITE)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["served_up_to"], 1)
        with self.factory() as db:
            state = guest.state_of(db.get(GuestInterview, sid))
            self.assertEqual(state["served_up_to"], 1)
            self.assertEqual(state["questions"][1]["text"], result.json()["question"])

    def test_pending_snapshot_does_not_expose_placeholder_questions(self):
        sid = self.open(True)
        with self.factory.begin() as db:
            item = db.get(GuestInterview, sid)
            state = guest.state_of(item)
            state["plan_status"] = "pending"
            item.state = guest.encoded(state)
            item.revision += 1
        data = self.client.get(fx.API + "/" + sid).json()
        self.assertEqual(data["plan_status"], "pending")
        self.assertNotIn("questions", data)
        self.assertFalse(data.get("question"))
        self.assertEqual(data["served_up_to"], -1)
        blocked = self.client.post(fx.API + "/" + sid + "/begin", json={}, headers=fx.WRITE)
        self.assertEqual(blocked.status_code, 409)
        with self.factory() as db:
            self.assertFalse(guest.state_of(db.get(GuestInterview, sid)).get("started_at"))
