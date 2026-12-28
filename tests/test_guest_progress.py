"""Conservative longitudinal comparison tests; no live model/network required."""
import copy
import unittest
from datetime import datetime, timedelta
from app.modules.interviews.guest_progress import comparison_key, previous_comparisons

def state(score=1):
    question = {"text":"What does a 503 mean?", "source":"reference", "reference_rule":"empty-api-response",
                "checks":[{"label":"Server error","terms":["503","error"]}]}
    row = {"text":"A 503 indicates a server error.", "review_source":"reference",
           "coverage":{"total":1,"matched":score,"rubric_version":"web-developer-reference-v3",
                       "checks":[{"label":"Server error","detected":bool(score),"evidence":"A 503 indicates a server error." if score else ""}]}}
    return {"role":"Backend Developer","level":"entry","focus":"balanced","article":"","duration_seconds":60,
            "answer_clock":"speech","finished":True,"questions":[question],"answers":[row]}

def entry(id, days, s=None, role=1, pending=False):
    return (id, datetime(2026,12,25)+timedelta(days=days), role, s if s is not None else state(), pending)

class GuestProgressTests(unittest.TestCase):
    def test_same_plan_uses_latest_strictly_earlier_session(self):
        newer=state(1); older=state(0); other=state(0); other["role"]="Data Analyst"
        rows=[entry("new",3,newer),entry("other",2,other,role=2),entry("old",1,older),entry("earliest",0,newer)]
        self.assertEqual(previous_comparisons(rows), {"new": (0,100), "old": (100,-100)})
        self.assertEqual(previous_comparisons([entry("a",0),entry("b",0)]),{})

    def test_config_plan_and_review_differences_are_not_comparable(self):
        base=state()
        for path,value in [
            (("role",),"Frontend"),(("level",),"senior"),(("focus",),"scenario"),(("article",),"example"),
            (("duration_seconds",),300),(("answer_clock",),"wall"),
            (("questions",0,"text"),"What does a 500 mean?"),(("questions",0,"reference_rule"),"other-rule"),
            (("questions",0,"checks",0,"terms"),["different"]),(("answers",0,"coverage","rubric_version"),"v4"),
        ]:
            new=copy.deepcopy(base); ref=new
            for index in path[:-1]: ref=ref[index]
            ref[path[-1]]=value
            with self.subTest(path=path):
                self.assertNotEqual(comparison_key(1,base,False),comparison_key(1,new,False))
                self.assertEqual(previous_comparisons([entry("new",2,new),entry("old",1,base)]),{})
        self.assertNotEqual(comparison_key(1,base,False),comparison_key(2,base,False))

    def test_pending_early_end_skips_and_unknown_rubrics_excluded(self):
        base=state()
        self.assertIsNone(comparison_key(1,base,True))
        for change in (
            lambda s:s.update(finished=False),
            lambda s:s["questions"].append(copy.deepcopy(s["questions"][0])),
            lambda s:s["answers"][0].update(skipped=True),
            lambda s:s["answers"][0].update(review_until="2026-01-01"),
            lambda s:s["answers"][0]["coverage"].pop("rubric_version"),
            lambda s:s["answers"][0].update(review_source="llm"),
            lambda s:s["questions"][0].update(source="adaptive"),
            lambda s:s["answers"][0]["coverage"].update(total=2),
        ):
            s=copy.deepcopy(base);change(s)
            self.assertIsNone(comparison_key(1,s,False))
        self.assertEqual(previous_comparisons([entry("new",2,base),entry("old",1,base,pending=True)]),{})

    def test_full_practice_probe_choice_does_not_change_scored_plan(self):
        a=state(); a["duration_seconds"]=900
        probe={"text":"Partial", "kind":"follow-up","source":"follow-up","parent_index":0,
               "probe_partial":"Partial","probe_strong":"Strong","checks":[]}
        a["questions"].append(probe)
        a["answers"].append({"text":"I explained this.","coverage":None,"review_source":None})
        b=copy.deepcopy(a);b["questions"][1].update(text="Strong",guidance="Branch-specific coaching")
        self.assertEqual(comparison_key(1,a,False),comparison_key(1,b,False))
        b["questions"][1]["probe_strong"]="Different"
        self.assertNotEqual(comparison_key(1,a,False),comparison_key(1,b,False))
        b=copy.deepcopy(a)
        b["answers"][1]["coverage"]=copy.deepcopy(b["answers"][0]["coverage"])
        self.assertIsNone(comparison_key(1,b,False))


    def test_extended_scored_probe_requires_same_selected_branch(self):
        a=state();a["duration_seconds"]=900
        q={"text":"Partial","kind":"follow-up","source":"follow-up","parent_index":0,
           "probe_partial":"Partial","probe_strong":"Strong","extended_rule":"backend:0:partial",
           "checks":[{"label":"Explains behavior","pattern":"explains behavior"}]}
        a["questions"].append(q)
        a["answers"].append({"text":"I explain the behavior.","review_source":"reference",
            "coverage":{"total":1,"matched":1,"rubric_version":"extended-reference-v1",
                        "checks":[{"label":"Explains behavior","detected":True,"evidence":"I explain the behavior."}]}})
        self.assertIsNotNone(comparison_key(1,a,False))
        b=copy.deepcopy(a)
        self.assertEqual(previous_comparisons([entry("a",1,a),entry("b",2,b)]),{"b":(100,0)})
        b["questions"][1].update(text="Strong",extended_rule="backend:0:strong")
        self.assertEqual(previous_comparisons([entry("a",1,a),entry("b",2,b)]),{})

    def test_history_markup_only_compares_matching_plan_and_preserves_links(self):
        import json
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import patch
        from app.modules.interviews import guest_routes
        other=state(0); other["role"]="Frontend Developer"
        data=[entry("new",3),entry("pending",2,state(0),pending=True),entry("other",1,other,role=2),entry("old",0,state(0))]
        items=[SimpleNamespace(id=i,created_at=d,category_id=r,state=json.dumps(s),pending=p) for i,d,r,s,p in data]
        db=SimpleNamespace(scalars=lambda _:items)
        request=SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(session_factory=lambda:nullcontext(db))))
        user=SimpleNamespace(id=1,name="Test")
        with patch.object(guest_routes.guest,"user_for",return_value=user), patch.object(guest_routes.guest,"pending",side_effect=lambda item:item.pending):
            response=guest_routes.guest_history(request)
        text=response.body.decode("utf-8")
        self.assertNotIn("Average practice score",text)
        self.assertIn("+100 percentage points vs previous comparable practice (0/100).",text)
        self.assertIn("Comparable repeat sessions: <strong data-comparable-count>1</strong>",text)
        self.assertIn("Preliminary coverage",text)
        for item in items:
            self.assertIn(f"/guest/report/{item.id}",text)
        self.assertIn('id="account-history-search"',text)
        with patch.object(guest_routes.guest,"user_for",return_value=user), patch.object(guest_routes.guest,"pending",side_effect=lambda item:item.pending):
            progress_text=guest_routes.guest_progress_page(request).body.decode("utf-8")
        trend=progress_text.split('id="account-trend"',1)[1].split("</section>",1)[0]
        self.assertIn("/guest/report/new",trend)
        self.assertIn("/guest/report/old",trend)
        self.assertNotIn("/guest/report/other",trend)
        self.assertNotIn("/guest/report/pending",trend)
        self.assertIn('value="100"',trend)
        self.assertIn('value="0"',trend)


if __name__=="__main__":
    unittest.main()
