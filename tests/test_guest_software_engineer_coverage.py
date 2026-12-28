"""Engineering fixtures for Software Engineer curated reference claims."""
import asyncio, copy, json, unittest
from pathlib import Path
from types import SimpleNamespace
from app.modules.interviews.guest_content import fallback_questions
from app.modules.interviews.guest import make_answer, contextualize_next
from app.integrations.guest_agents import LocalAgents, TurnReview

def answer(question, text):
    return make_answer(question,SimpleNamespace(text=text,duration_ms=None,lighting=None,capture="voice"))

class SoftwareEngineerCoverageTests(unittest.TestCase):
    def test_corpus(self):
        qs=fallback_questions("software-engineering","balanced","")
        cases=json.loads((Path(__file__).resolve().parents[1]/"docs/SOFTWARE_ENGINEER_COVERAGE_CORPUS.json").read_text(encoding="utf-8"))["cases"]
        for c in cases:
            with self.subTest(question=c["question"],case=c["case"]):
                row=answer(qs[c["question"]-1],c["answer"])
                self.assertEqual([i for i,x in enumerate(row["coverage"]["checks"]) if x["detected"]],c["expected_indices"])
                for x in row["coverage"]["checks"]:
                    if x["detected"]:
                        self.assertIn(x["evidence"],c["answer"])
                        self.assertGreater(len(x["evidence"]),8)
                self.assertEqual(row["coverage"]["rubric_version"],"software-engineer-reference-v4")

    def test_question_sets_and_feedback(self):
        q=fallback_questions("software-engineering","balanced","")
        self.assertEqual(len(q),3)
        a=answer(q[0],"Reject negative reservations.")
        self.assertTrue(a["improvement"])
        state={"questions":copy.deepcopy(q),"answers":[a]}
        contextualize_next(state,1)
        self.assertIn("boundary",state["questions"][1]["text"].lower())
        self.assertEqual(state["questions"][1]["checks"],q[1]["checks"])
        self.assertNotIn("reject negative reservations",state["questions"][1]["text"].lower())
        self.assertTrue(fallback_questions("data-analyst","balanced","")[0]["reference_rule"])
        self.assertNotIn("reference_rule",fallback_questions("software-engineering","behavioral","")[0])
        self.assertNotIn("reference_rule",fallback_questions("software-engineering","balanced","caching")[0])

    def test_role_specific_model_gate(self):
        qs=fallback_questions("software-engineering","balanced","")
        class Fixture(LocalAgents):
            def __init__(self,q):
                super().__init__("test");self.q=q
            async def run(self,name,context,schema):
                return TurnReview(q=self.q,criteria=["Describes validation","Explains expected result"],evidence=["","",""],tip="Explain how you verified the result.")
        for follow,expected in [("Which unit test exercises the reservation boundary?","adaptive"),("What is your favorite dessert?","reference"),("What tests do you perform on your favorite cake?","reference"),(qs[1]["text"],"reference")]:
            with self.subTest(follow=follow):
                state={"role":"Software Engineer","level":"entry","focus":"balanced","article_focus":"","questions":copy.deepcopy(qs),"answers":[answer(qs[0],"Reject negative reservations.")],"finished":False}
                before=state["answers"][0]["improvement"]
                asyncio.run(Fixture(follow).improve_turn(state,0))
                self.assertEqual(state["questions"][1]["source"],expected)
                self.assertEqual(state["answers"][0]["improvement"],before)

if __name__=="__main__":
    unittest.main()
