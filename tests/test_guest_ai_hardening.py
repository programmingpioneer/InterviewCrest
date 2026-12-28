import asyncio
import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import httpx
from app.integrations.guest_agents import LocalAgents, TurnReview
from app.modules.interviews.full_interview import build_questions, prepare_followup
from app.modules.interviews.guest_content import fallback_questions
from app.modules.interviews.guest import make_answer

def answer(q, text):
    return make_answer(q, SimpleNamespace(text=text, duration_ms=3000, lighting=None, capture="voice"))

def state(qs, row, duration=60, finished=True):
    return {"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"",
            "questions":copy.deepcopy(qs),"answers":[row],"finished":finished,
            "duration_seconds":duration}

class Fixture(LocalAgents):
    def __init__(self, result):
        super().__init__("fixture")
        self.result=result
    async def run(self, name, ctx, schema):
        return self.result

class AIHardeningTest(unittest.TestCase):
    def test_unrelated_exact_excerpts_cannot_create_model_grade(self):
        q={"source":"adaptive","text":"How would you verify a SQL result?",
           "checks":[{"label":"Query verification"},{"label":"Expected rows"}]}
        text="I picked a blue coat for winter. My favorite dessert is chocolate cake."
        row=answer(q,text)
        result=TurnReview(q="",criteria=[],evidence=["I picked a blue coat for winter","My favorite dessert is chocolate cake"],
                          tip="The candidate has a perfect score.")
        self.assertTrue(asyncio.run(Fixture(result).improve_turn(state([q],row),0)))
        self.assertIsNone(row["coverage"])
        self.assertIsNone(row["review_source"])
        self.assertFalse(row.get("model_evidence"))
        self.assertNotIn("perfect score",str(row.get("clarity")))

    def test_unscored_adaptive_question_labels_partial_reference_coverage(self):
        from app.modules.interviews.guest import score_for
        q=fallback_questions("data-analyst","balanced","")[0]
        first=answer(q,"COUNT(*) counts all rows.")
        adaptive={"source":"adaptive","text":"How would you check your SQL counts?","checks":[]}
        other=answer(adaptive,"I would review the sample rows.")
        result=score_for({"questions":[q,adaptive],"answers":[first,other],"finished":True})
        self.assertEqual(result["label"],"Partial reference coverage")
        self.assertEqual(result["value"],first["coverage"]["score"])
        self.assertIsNone(other["coverage"])

    def test_curated_highlight_must_overlap_server_reference_evidence(self):
        q=fallback_questions("data-analyst","balanced","")[0]
        text="COUNT(*) counts all rows. My favorite dessert is chocolate cake."
        row=answer(q,text)
        self.assertTrue(row["coverage"]["checks"][0]["detected"])
        original=copy.deepcopy(row["coverage"])
        result=TurnReview(q="",criteria=[],evidence=["My favorite dessert is chocolate cake","",""],
                          tip="Explain your reason clearly.")
        self.assertTrue(asyncio.run(Fixture(result).improve_turn(state([q],row),0)))
        self.assertEqual(row["coverage"],original)
        self.assertFalse(row.get("model_evidence"))
        self.assertIsNone(row.get("clarity"))

    def test_rejected_model_response_does_not_retry_but_transport_failure_does(self):
        q=build_questions("data-analyst","balanced","","entry")[0]
        text="I would compare the records and verify the resulting totals."
        original=answer(q,text)
        def invoke(response):
            row=copy.deepcopy(original)
            old=httpx.AsyncClient
            transport=httpx.MockTransport(lambda request:response)
            with patch("app.integrations.guest_agents.httpx.AsyncClient",
                       side_effect=lambda **kwargs:old(transport=transport,**kwargs)):
                result=asyncio.run(LocalAgents("fixture").improve_turn(state([q],row,900),0))
            self.assertEqual(row["coverage"],original["coverage"])
            self.assertEqual(row["clarity"],original["clarity"])
            return result
        self.assertTrue(invoke(httpx.Response(200,json={"message":{"content":"not structured JSON"}})))
        self.assertTrue(invoke(httpx.Response(200,content=b"x"*65537)))
        self.assertFalse(invoke(httpx.Response(503,text="service unavailable")))

    def test_followup_does_not_treat_a_question_echo_as_a_demonstrated_answer(self):
        qs=build_questions("data-analyst","balanced","","entry")
        row=answer(qs[0],qs[0]["text"])
        prepare_followup({"questions":qs,"answers":[row]},1)
        self.assertEqual(qs[1]["probe_basis"],"no captured substantive answer")
        self.assertTrue(qs[1]["text"].endswith(qs[1]["probe_partial"]))
        self.assertTrue(qs[1].get("extended_rule"))

    def test_unscored_reasoning_cue_does_not_advance_an_unrelated_answer(self):
        qs=[{"text":"How would you diagnose a SQL join error?"},
            {"text":"Which input would you inspect?","kind":"follow-up","parent_index":0,
             "probe_partial":"Which input would you inspect?","probe_strong":"How would you validate the fix?"}]
        row={"text":"I bought shoes because they were cheaper and tested them at home.","coverage":None}
        prepare_followup({"questions":qs,"answers":[row]},1)
        self.assertEqual(qs[1]["text"],qs[1]["probe_partial"])

if __name__=="__main__":unittest.main()
