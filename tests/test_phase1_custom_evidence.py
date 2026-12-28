import asyncio
import unittest
from types import SimpleNamespace
from app.integrations.guest_agents import LocalAgents,TurnReview
from app.modules.interviews import guest


class ModelFeedback(LocalAgents):
    def __init__(self,evidence):
        super().__init__("fixture")
        self.evidence=evidence
    async def run(self,*args):
        return TurnReview(q="",criteria=[],evidence=self.evidence,tip="Explain your reasoning.")


class CustomReferenceEvidence(unittest.TestCase):
    def make_state(self):
        q={"text":"How would you check the artifact condition?","source":"adaptive","kind":"core",
           "checks":[{"label":"Artifact condition"},{"label":"Conservation plan"}]}
        text="I checked the artifact condition before packing the exhibit."
        row=guest.make_answer(q,SimpleNamespace(text=text,duration_ms=None,lighting=None,capture="voice"))
        return {"role":"Museum Curator","custom_role":"Museum Curator","plan_version":"cloud-custom-v1",
                "level":"entry","focus":"technical","article_focus":"","questions":[q],"answers":[row],
                "finished":True,"duration_seconds":60}
    def test_exact_related_quote_is_qualitative_only(self):
        state=self.make_state()
        asyncio.run(ModelFeedback(["I checked the artifact condition",""]).improve_turn(state,0))
        row=state["answers"][0]
        self.assertEqual(row["ai_reference_feedback"][0]["evidence"],"I checked the artifact condition")
        self.assertFalse(row["ai_reference_feedback"][1]["evidence"])
        self.assertIsNone(guest.score_for(state)["value"])
        self.assertIsNone(row["coverage"])
    def test_irrelevant_or_invented_quote_is_not_linked(self):
        state=self.make_state()
        asyncio.run(ModelFeedback(["before packing the exhibit","I built a conservation plan"]).improve_turn(state,0))
        row=state["answers"][0]
        self.assertFalse(any(x.get("evidence") for x in row.get("ai_reference_feedback",[])))
        self.assertIsNone(row["coverage"])
