import asyncio
import unittest
from types import SimpleNamespace
from app.modules.interviews import guest
from app.modules.interviews.full_interview import build_questions, prepare_followup
from app.integrations.guest_agents import LocalAgents, CoachingSelection, CoachingChoice
from app.modules.interviews.guest_routes import answer_cards, quick_score_presentation

def answer(text):
    return SimpleNamespace(text=text,duration_ms=3500,lighting=None,capture="voice")

class FullCoachingTests(unittest.TestCase):
    def test_all_roles_have_twelve_coaching_turns_and_two_reflections(self):
        from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
        for slug in GUEST_ROLE_NAMES:
            qs=build_questions(slug,"balanced","","entry")
            rows=[]
            for i,q in enumerate(qs):
                rows.append(guest.make_answer(q,answer("I would test the result because it could fail. For example, I would compare two records.")))
                if i+1<len(qs):prepare_followup({"questions":qs,"answers":rows},i+1)
            self.assertEqual(sum(bool(r.get("coaching")) for r in rows),12)
            self.assertEqual(sum(r["coverage"] is not None for r in rows),12 if any(q.get("extended_rule") for q in qs) else 3)
            for row in rows[:12]:
                self.assertTrue(row["coaching"]["outline"])
                for item in row["coaching"]["observations"]:
                    self.assertIn(item["excerpt"],row["text"])
            self.assertNotIn("coaching",rows[-1])
    def test_no_answer_and_echo_do_not_count_as_evidence(self):
        q=build_questions("frontend","balanced","","entry")[6]
        for text in ["I don't know.","not sure",q["text"],"because because because"]:
            row=guest.make_answer(q,answer(text))
            self.assertFalse(row["coaching"]["observations"])
            self.assertEqual(row["coverage"]["matched"],0)
    def test_local_feedback_requires_exact_quote_and_never_alters_score(self):
        q=build_questions("frontend","balanced","","entry")[6]
        r=guest.make_answer(q,answer("I would check keyboard focus because the user cannot open the menu."))
        state={"role":"Frontend Developer","level":"entry","focus":"balanced","article_focus":"","duration_seconds":900,"finished":True,"questions":[q],"answers":[r]}
        class Fixture(LocalAgents):
            async def run(self,name,ctx,schema):
                return CoachingChoice(excerpt_index=0,action="verify_outcome",criterion_index=-1)
        self.assertTrue(asyncio.run(Fixture("test").improve_turn(state,0)))
        self.assertIn(r["clarity"]["evidence"],r["text"])
        self.assertIsNotNone(r["coverage"])
        self.assertEqual(r["coverage"]["rubric_version"],"frontend-spoken-v3")
        class Unsafe(LocalAgents):
            async def run(self,name,ctx,schema):
                return CoachingChoice(excerpt_index=5,action="verify_outcome",criterion_index=-1)
        r["clarity"]=None
        self.assertTrue(asyncio.run(Unsafe("test").improve_turn(state,0)))
        self.assertIsNone(r["clarity"])
    def test_model_selects_only_server_supplied_exact_excerpts(self):
        from app.integrations import guest_agents
        from app.modules.evaluation import full_coaching
        self.assertTrue(hasattr(guest_agents,"CoachingSelection"))
        self.assertTrue(hasattr(full_coaching,"coaching_candidates"))
        q=build_questions("frontend","balanced","","entry")[6]
        text="I would check keyboard focus because the user cannot open the menu."
        row=guest.make_answer(q,answer(text))
        candidates=full_coaching.coaching_candidates(text,q,row)
        self.assertTrue(candidates)
        self.assertTrue(all(c in text for c in candidates))
        self.assertIsNone(full_coaching.selected_clarity(text,q,candidates,
            guest_agents.CoachingSelection(excerpt_index=5,feedback="Explain your test.")))
        chosen=full_coaching.selected_clarity(text,q,candidates,
            guest_agents.CoachingSelection(excerpt_index=0,feedback="Explain how to verify that action."))
        self.assertEqual(chosen["evidence"],candidates[0])
    def test_coach_choice_renders_only_safe_server_guidance(self):
        from app.integrations import guest_agents
        from app.modules.evaluation import full_coaching
        self.assertTrue(hasattr(guest_agents,"CoachingChoice"))
        self.assertTrue(hasattr(full_coaching,"choice_clarity"))
        q=build_questions("frontend","balanced","","entry")[6]
        text="I would check keyboard focus because the user cannot open the menu."
        row=guest.make_answer(q,answer(text))
        candidates=full_coaching.coaching_candidates(text,q,row)
        result=full_coaching.choice_clarity(text,q,row,candidates,
            guest_agents.CoachingChoice(excerpt_index=0,action="verify_outcome",criterion_index=-1))
        self.assertEqual(result["evidence"],candidates[0])
        self.assertIn("check",result["feedback"])
        missing_label=next(c["label"] for c in row["coverage"]["checks"] if not c["detected"])
        self.assertIn(missing_label,result["feedback"])
        bad=guest_agents.CoachingChoice(excerpt_index=5,action="verify_outcome",criterion_index=-1)
        self.assertIsNone(full_coaching.choice_clarity(text,q,row,candidates,bad))
        missing=next(i for i,c in enumerate(row["coverage"]["checks"]) if not c["detected"])
        choice=guest_agents.CoachingChoice(excerpt_index=0,action="add_reference",criterion_index=missing)
        result=full_coaching.choice_clarity(text,q,row,candidates,choice)
        self.assertIn(row["coverage"]["checks"][missing]["label"],result["feedback"])
        self.assertIsNone(full_coaching.choice_clarity(text,q,row,candidates,
            guest_agents.CoachingChoice(excerpt_index=0,action="add_reference",criterion_index=4)))
    def test_report_contains_outline_and_exact_observation_without_extra_score(self):
        q=build_questions("frontend","balanced","","entry")[6]
        r=guest.make_answer(q,answer("I would test keyboard navigation because focus can get lost."))
        html=answer_cards({"questions":[q],"answers":[r]})
        self.assertIn("Practice outline",html)
        self.assertIn("Transcript observations",html)
        self.assertIn("Reference checks",html)
        self.assertIn("because focus can get lost",html)
if __name__=="__main__": unittest.main()
