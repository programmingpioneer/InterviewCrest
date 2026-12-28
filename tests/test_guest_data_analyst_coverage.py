"""Proposed domain fixture expectations, not a human-calibrated grading benchmark."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from app.modules.interviews.guest import make_answer
from app.modules.interviews.guest_content import fallback_questions

class DataAnalystCoverageTests(unittest.TestCase):
    def test_curated_corpus(self):
        questions=fallback_questions("data-analyst","balanced","")
        cases=json.loads((Path(__file__).resolve().parents[1]/"docs/DATA_ANALYST_COVERAGE_CORPUS.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(question=case["question"],case=case["case"]):
                result=make_answer(questions[case["question"]-1],SimpleNamespace(text=case["answer"],duration_ms=None,lighting=None,capture="voice"))
                coverage=result["coverage"]
                actual=[i for i,c in enumerate(coverage["checks"]) if c["detected"]]
                self.assertEqual(actual,case["expected_indices"])
                for c in coverage["checks"]:
                    if c["detected"]:
                        self.assertIn(c["evidence"],case["answer"])
                        self.assertGreater(len(c["evidence"]),8)

    def test_legacy_and_other_role_rules_remain_unchanged(self):
        from app.modules.evaluation.reference import detect
        from app.modules.interviews.guest_content import fallback_questions
        for role,focus,article in [("data-analyst","behavioral",""),("data-analyst","balanced","clear-wording"),("financial-analyst","balanced","")]:
            q=fallback_questions(role,focus,article)[0]
            self.assertNotIn("reference_rule",q)
        q=fallback_questions("data-analyst","balanced","")[0]
        q.pop("reference_rule")
        text="COUNT(*) COUNT(score) null because missing scores"
        result=make_answer(q,SimpleNamespace(text=text,duration_ms=None,lighting=None,capture="voice"))
        from app.modules.evaluation.reference import RUBRIC
        self.assertEqual(result["coverage"],{**detect(text,q["text"],q),"rubric_version":RUBRIC})

    def test_adaptive_rejects_planned_duplicate_irrelevant_and_nonanswer(self):
        import asyncio,copy
        from app.integrations.guest_agents import LocalAgents,TurnReview
        qs=fallback_questions("data-analyst","balanced","")
        answer="COUNT(*) counts all rows."
        class Fixture(LocalAgents):
            def __init__(self,question):
                super().__init__("fixture")
                self.question=question
            async def run(self,name,context,schema):
                return TurnReview(q=self.question,criteria=["Explains the check","States the outcome"],evidence=["","",""],tip="Explain how you checked the counts.")
        for q,speech in [(qs[1]["text"],answer),("What kind of desserts do you like?",answer),("How would you check your SQL counts?","I do not know.")]:
            with self.subTest(question=q):
                state={"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"","questions":copy.deepcopy(qs),"answers":[make_answer(qs[0],SimpleNamespace(text=speech,duration_ms=None,lighting=None,capture="voice"))],"finished":False}
                asyncio.run(Fixture(q).improve_turn(state,0))
                self.assertEqual(state["questions"][1]["source"],"reference")
        state={"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"","questions":copy.deepcopy(qs),"answers":[make_answer(qs[0],SimpleNamespace(text=answer,duration_ms=None,lighting=None,capture="voice"))],"finished":False}
        asyncio.run(Fixture("How would you check your SQL counts?").improve_turn(state,0))
        self.assertEqual(state["questions"][1]["source"],"adaptive")

    def test_reference_feedback_is_grounded_and_not_overwritten_by_unverified_ai(self):
        import asyncio
        from app.integrations.guest_agents import LocalAgents,TurnReview
        q=fallback_questions("data-analyst","balanced","")
        speech="I would use COUNT(*) to count all rows, and COUNT(score) to count non-null scores."
        answer=make_answer(q[0],SimpleNamespace(text=speech,duration_ms=3000,lighting=None,capture="voice"))
        self.assertIn("missing",answer["improvement"].lower())
        before=answer["improvement"]
        class Misleading(LocalAgents):
            async def run(self,name,context,schema):
                return TurnReview(q="How would you check SQL counts?",criteria=["Describes a test","States expected result"],evidence=["","",""],tip="Use DISTINCT to count sessions correctly.")
        state={"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"","questions":q,"answers":[answer],"finished":False}
        asyncio.run(Misleading("test").improve_turn(state,0))
        self.assertEqual(answer["improvement"],before)
        self.assertIsNone(answer["clarity"])

    def test_model_cannot_credit_negated_or_overlapping_adaptive_evidence(self):
        import asyncio
        from app.integrations.guest_agents import LocalAgents,TurnReview
        class Fixture(LocalAgents):
            def __init__(self,quotes):
                super().__init__("fixture");self.quotes=quotes
            async def run(self,name,context,schema):
                return TurnReview(q="",criteria=[],evidence=self.quotes,tip="Provide a concrete verification example.")
        for text,quotes in [("I did not verify the records. I skipped the comparison.",["I did not verify the records","I skipped the comparison"]),("I verified the source records and compared totals.",["I verified the source records","verified the source records and compared totals"])]:
            state={"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"","questions":[{"source":"adaptive","text":"How did you verify it?","checks":[{"label":"Verification"},{"label":"Comparison"}]}],"answers":[{"text":text,"coverage":None}],"finished":True}
            asyncio.run(Fixture(quotes).improve_turn(state,0))
            self.assertIsNone(state["answers"][0]["coverage"])

if __name__=="__main__":
    unittest.main()
