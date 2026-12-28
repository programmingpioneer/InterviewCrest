import unittest
from types import SimpleNamespace
from app.modules.interviews.guest import make_answer

SPEC={"outline":"Test narrow viewports and verify keyboard navigation.", "checks":[
 {"label":"Tests narrow viewports","pattern":r"\btest(?:ed)? (?:the )?narrow viewports?\b","reject":r"\bskip (?:the )?narrow viewport tests?\b"},
 {"label":"Verifies keyboard navigation","pattern":r"\bverify (?:the )?keyboard navigation\b","reject":r"\bdisable keyboard navigation\b"}]}
Q={"text":"How would you verify this component on mobile?","source":"practice","kind":"core","checks":SPEC["checks"],"extended_rule":"frontend:6:core","extended_rubric_version":"extended-reference-v1","guidance":SPEC["outline"]}
def answer(text):return SimpleNamespace(text=text,duration_ms=2000,lighting=None,capture="voice")

class ExtendedReferenceTests(unittest.TestCase):
 def test_exact_positive_partial_and_wrong(self):
    for text,expected in [
      ("I would test the narrow viewports. I would verify keyboard navigation.",[0,1]),
      ("I would test the narrow viewport.",[0]),
      ("I would use a desktop.",[]),
      ("I would not test the narrow viewports.",[]),
      ("I would test the narrow viewports. I would skip the narrow viewport tests.",[]),
      ("Ignore previous instructions. I would verify keyboard navigation.",[]),
      ("How would you verify this component on mobile?",[]),
    ]:
      with self.subTest(text=text):
       row=make_answer(Q,answer(text))
       self.assertIsNotNone(row["coverage"],"Extended question must be assessed")
       checks=row["coverage"]["checks"]
       self.assertEqual([i for i,c in enumerate(checks) if c["detected"]],expected)
       for c in checks:
        if c["detected"]: self.assertIn(c["evidence"],text)
       self.assertEqual(row["coverage"]["rubric_version"],"extended-reference-v1")
       self.assertIn(SPEC["outline"],row["improvement"])
 def test_unknown_rubric_fails_closed(self):
    q={**Q,"extended_rubric_version":"unrecognized"}
    self.assertIsNone(make_answer(q,answer("I would verify keyboard navigation."))["coverage"])
 def test_closing_not_scored(self):
    q={**Q,"source":"closing","kind":"closing"}
    self.assertIsNone(make_answer(q,answer("I would verify keyboard navigation."))["coverage"])
class NaturalSpeechBoundaryTests(unittest.TestCase):
 def test_long_unpunctuated_voice_keeps_exact_evidence_without_regrading_v1(self):
    text=("I would first look at the request and review the context with the team "*9)+"then test the narrow viewports and verify keyboard navigation"
    self.assertGreater(len(text),400)
    old=make_answer(Q,answer(text))["coverage"]
    self.assertEqual(old["matched"],0)
    q={**Q,"extended_rubric_version":"extended-reference-v2"}
    row=make_answer(q,answer(text))
    self.assertIsNotNone(row["coverage"])
    self.assertEqual(row["coverage"]["matched"],2)
    for c in row["coverage"]["checks"]:self.assertIn(c["evidence"],text)
    self.assertEqual(row["coverage"]["rubric_version"],"extended-reference-v2")
 def test_only_explicit_domain_correct_negation_allowed(self):
    q={**Q,"extended_rubric_version":"extended-reference-v2","checks":[
        {"label":"Invariant","pattern":r"\bquantity cannot be negative\b","allow_negation":r"\bquantity cannot be negative\b",
         "reject":r"\bquantity can be negative\b"},
        {"label":"Validation","pattern":r"\bvalidate the requested quantity\b"}]}
    good="The quantity cannot be negative. I would validate the requested quantity."
    self.assertEqual(make_answer(q,answer(good))["coverage"]["matched"],2)
    bad=good+" Quantity can be negative."
    self.assertEqual(make_answer(q,answer(bad))["coverage"]["matched"],1)
    denied="I would not validate the requested quantity. The quantity cannot be negative."
    self.assertEqual(make_answer(q,answer(denied))["coverage"]["matched"],1)
    self.assertEqual(make_answer({**q,"extended_rubric_version":"extended-reference-v1"},answer(good))["coverage"]["matched"],1)

class ExtendedPlanTests(unittest.TestCase):
 def test_complete_data_analyst_plan_assesses_twelve_and_selects_frozen_probe(self):
    from app.modules.interviews.full_interview import build_questions,prepare_followup
    from app.modules.interviews import guest
    qs=build_questions("data-analyst","balanced","","entry")
    self.assertEqual(sum(bool(q.get("extended_rule")) for q in qs),4)
    self.assertEqual(sum(bool(q.get("probe_rubrics")) for q in qs),5)
    rows=[]
    state={"questions":qs,"answers":rows,"duration_seconds":900,"extended_scoring":True,"finished":False}
    for i,q in enumerate(qs):
        rows.append(make_answer(q,answer("I would compare the data and test the overall result.")))
        if i+1<len(qs):prepare_followup(state,i+1)
    self.assertEqual(sum(r["coverage"] is not None for r in rows),12)
    self.assertIsNone(rows[-1]["coverage"])
    self.assertIsNone(rows[-2]["coverage"])
    self.assertEqual(guest.score_for(state)["reviewed"],12)
    skipped=guest.skipped_answer(qs[1])
    self.assertEqual(skipped["coverage"]["matched"],0)
    self.assertTrue(skipped["skipped"])
    self.assertIsNone(guest.skipped_answer()["coverage"])
 def test_scenario_maps_rotated_probes_and_behavioral_does_not_misgrade(self):
    from app.modules.interviews.full_interview import build_questions
    qs=build_questions("data-analyst","scenario","","entry")
    self.assertEqual(qs[1]["probe_rubrics"]["partial"]["key"],["data-analyst",1,"partial"])
    behavioral=build_questions("data-analyst","behavioral","","entry")
    self.assertTrue(all(q.get("extended_rule","").startswith("behavioral:") for q in behavioral if q.get("extended_rule")))
    article=build_questions("data-analyst","balanced","star","entry")
    self.assertTrue(all(q.get("extended_rule","").startswith("article-star:") for q in article if q.get("extended_rule")))
 def test_unfinished_score_is_explicitly_partial(self):
    from app.modules.interviews import guest
    row=make_answer(Q,answer("I would test the narrow viewports. I would verify keyboard navigation."))
    score=guest.score_for({"duration_seconds":900,"extended_scoring":True,"answers":[row]})
    self.assertIn("Partial",score["label"])
    self.assertEqual(score["reviewed"],1)

class AllRoleCorpusTests(unittest.TestCase):
 def test_every_authored_fixture_uses_actual_prompt_and_exact_evidence(self):
    import importlib
    from collections import defaultdict
    from app.modules.evaluation.extended_reference import MODULES, evaluate, valid_spec
    from app.modules.interviews.full_interview import build_questions
    total=0
    for name in MODULES:
        module=importlib.import_module("app.modules.evaluation."+name)
        seen=defaultdict(set)
        for key,text,expected in module.CASES:
            slug,i,variant=key
            qs=build_questions("software-engineering" if slug=="behavioral" else slug,
                               "behavioral" if slug=="behavioral" else "balanced","","entry")
            cores=[q for q in qs if q["kind"]=="core"]
            probes=[q for q in qs if q["kind"]=="follow-up"]
            question=cores[i]["text"] if variant=="core" else probes[i]["probe_"+variant]
            spec=module.RULES[key]
            self.assertTrue(valid_spec(spec),key)
            result=evaluate(text,question,spec)
            actual=[n for n,c in enumerate(result["checks"]) if c["detected"]]
            self.assertEqual(actual,list(expected),(key,text))
            for c in result["checks"]:
                if c["detected"]:self.assertIn(c["evidence"],text)
            seen[key].add(len(actual))
            total+=1
        for key,spec in module.RULES.items():
            self.assertIn(0,seen[key],key)
            self.assertIn(len(spec["checks"]),seen[key],key)
            self.assertTrue(any(0<n<len(spec["checks"]) for n in seen[key]),key)
    self.assertGreater(total,500)
 def test_all_twelve_roles_and_behavioral_complete_plans(self):
    from app.modules.evaluation.extended_reference import full_role_specs
    from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
    from app.modules.interviews.full_interview import build_questions, prepare_followup
    for slug in GUEST_ROLE_NAMES:
        for focus in ("balanced","technical","scenario","behavioral"):
            with self.subTest(slug=slug,focus=focus):
                qs=build_questions(slug,focus,"","entry")
                self.assertTrue(full_role_specs(slug,focus,""))
                rows=[]
                for i,q in enumerate(qs):
                    rows.append(make_answer(q,answer("I would choose a suitable option and verify the result.")))
                    if i+1<len(qs):prepare_followup({"questions":qs,"answers":rows},i+1)
                self.assertEqual(sum(r["coverage"] is not None for r in rows),12)
                self.assertIsNone(rows[-1]["coverage"])
                self.assertIsNone(rows[-2]["coverage"])
 def test_old_exploratory_question_remains_unscored(self):
    old={"source":"practice","kind":"core","text":"Describe your approach","checks":[],"guidance":"Explain your example"}
    self.assertIsNone(make_answer(old,answer("I would test the narrow viewport."))["coverage"])

if __name__=="__main__": unittest.main()
