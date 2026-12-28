import unittest
from app.modules.interviews.guest_report_view import observation_data

class ReportEvidenceTests(unittest.TestCase):
    def test_uses_only_capture_data(self):
        data=observation_data({"answers":[{"text":"um actual answer","capture":"voice","duration":5000,"lighting":"moderate","coverage":{"total":2,"matched":1}},{"text":"","skipped":True,"capture":"none","duration":None,"lighting":None}]})
        self.assertEqual(data["captured_ms"],5000)
        self.assertEqual(data["fillers"],1)
        self.assertEqual(data["lights"],{"dim":0,"moderate":1,"bright":0})
        self.assertEqual(data["points"][0]["seconds"],5)
        self.assertIsNone(data["points"][1]["pace"])
        self.assertNotIn("stress_score",data)
    def test_no_capture_is_unavailable(self):
        data=observation_data({"answers":[]})
        self.assertIsNone(data["pace"])
        self.assertIsNone(data["fillers"])
        self.assertEqual(data["captured_ms"],0)
        self.assertEqual(data["points"],[])

class ReportDetailTests(unittest.TestCase):
    def test_missing_telemetry_and_zero_are_distinct(self):
        from app.modules.interviews.guest_report_details import report_details
        from tests.test_guest_progress import state,entry
        from html import unescape
        import json
        s=state(0);s["answers"][0].update(capture="voice",duration=5000)
        result=report_details(s,"role=1","a",[entry("a",0,s)])
        hero=json.loads(unescape(result["DETAIL_HERO"]))
        self.assertEqual(hero["accuracy"]["value"],"0")
        self.assertEqual(hero["accuracy"]["percent"],0)
        self.assertEqual(hero["expression"]["value"],"—")
        self.assertEqual(hero["stress"]["value"],"0")
        self.assertIn("Not measured",result["ACCURACY_DETAIL"])
        self.assertNotIn("98.4%",result["ACCURACY_DETAIL"])

    def test_history_compares_only_matching_owned_plan_records(self):
        from app.modules.interviews.guest_report_details import history_layout
        from tests.test_guest_progress import state,entry
        other=state(1);other["role"]="Different role"
        markup=history_layout([entry("new",2,state(1)),entry("other",1,other,role=2),entry("old",0,state(0))],"new")
        self.assertIn("+100 pts",markup)
        self.assertIn("Attempt 2",markup)
        self.assertNotIn("Attempt 3",markup)
        self.assertIn("No comparable previous attempt",markup)
        self.assertEqual(markup.count("data-history-record"),3)

class PlannedFeedbackTests(unittest.TestCase):
    def test_unanswered_slots_keep_null_scores_and_actual_zero_distinct(self):
        from app.modules.interviews.guest_report_plan import completion_points, score_plan_cards
        from tests.test_guest_progress import state
        import copy
        s=state(0);s["questions"] += [copy.deepcopy(s["questions"][0])]
        original=copy.deepcopy(s)
        points=completion_points(s,[{"q":1,"score":0,"matched":0,"criteria":1,"pace":None,"seconds":None}])
        self.assertEqual(points[0]["score"],0)
        self.assertIsNone(points[1]["score"])
        self.assertEqual(points[1]["status"],"Not answered")
        self.assertIn("Server error",points[1]["planned_labels"])
        self.assertEqual(s,original)
        self.assertIn("Not assessed",score_plan_cards(points))
        self.assertIn("0 / 100",score_plan_cards(points))

    def test_empty_report_has_all_planned_questions_and_no_fake_scores(self):
        from app.modules.interviews.guest_report_details import report_details
        from tests.test_guest_progress import state
        from html import unescape
        import json
        s=state();s["answers"]=[]
        data=report_details(s,"role=1","a",[])
        hero=json.loads(unescape(data["DETAIL_HERO"]))
        self.assertIsNone(hero["accuracy"]["percent"])
        self.assertIn("No answer submitted",data["QUESTIONS_DETAIL"])
        self.assertIn("Not assessed",data["QUESTIONS_DETAIL"])
        self.assertIn("Future repeat",data["HISTORY_DETAIL"])

    def test_guest_preview_does_not_repeat_answer_derived_prompt(self):
        from app.modules.interviews.guest_report_plan import completion_points,planned_evidence
        s={"questions":[{"source":"follow-up","parent_index":0,"text":"Private answer-derived prompt","guidance":"Private derived guidance","checks":[{"label":"Private excerpt"}]}],"answers":[]}
        private=completion_points(s,[])
        public=completion_points(s,[],public_preview=True)
        self.assertIn("Private answer-derived prompt",private[0]["prompt"])
        self.assertNotIn("Private",str(public))
        self.assertNotIn("Private",str(planned_evidence(s,True)))

class RelevantAgentEvidenceTests(unittest.TestCase):
    def test_agent_cards_prioritize_later_measured_observation_and_action(self):
        import copy
        from tests.test_guest_progress import state
        from app.modules.interviews.guest_report_view import report_values
        s=state(0);s["questions"]*=4;s["answers"]=[copy.deepcopy(s["answers"][0]) for _ in range(4)]
        for r in s["answers"]:r.update(capture="voice",duration=5000,lighting="moderate",camera_motion="steady")
        s["answers"][3].update(text="um uh I would check the result",lighting="dim",camera_motion="movement")
        v=report_values(s,None,"role=1","test",{})
        self.assertIn("Q4",v["AGENT_STRESS"]);self.assertIn("Q4",v["AGENT_EXPRESSION"])
        self.assertIn("Next practice",v["AGENT_STRESS"]);self.assertIn("soft front lighting",v["AGENT_EXPRESSION"])
        self.assertIn("Next practice",v["AGENT_CONFIDENCE"]);self.assertIn("Next practice",v["AGENT_ACCURACY"])
        self.assertIn("not inferred",v["AGENT_STRESS"]);self.assertIn("not a confidence rating",v["AGENT_CONFIDENCE"])
    def test_no_measurement_produces_no_personal_inference(self):
        from tests.test_guest_progress import state
        from app.modules.interviews.guest_report_view import report_values
        s=state();s["answers"]=[]
        v=report_values(s,None,"role=1","test",{})
        self.assertIn("No captured voice observations",v["AGENT_STRESS"]);self.assertIn("No camera observations",v["AGENT_EXPRESSION"])
        self.assertIn("No captured voice observations",v["AGENT_CONFIDENCE"])
