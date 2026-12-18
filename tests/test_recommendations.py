import unittest
from pathlib import Path
from app.modules.evaluation.recommendations import suggest_guides,GUIDES
from app.modules.evaluation.service import EvaluationReport

def report(*topics):
    return EvaluationReport.model_validate({
        "rubric":"general-practice-v1","overall":70,"communication":65,"technical":None,
        "strengths":["Example"],"improvements":list(topics) or ["Rehearse"],
        "next_steps":["Practice"],"answers":[{"sequence":i,"evidence":"Example","feedback":"Rehearse"} for i in (1,3,5)]})

class GuideRecommendationTests(unittest.TestCase):
    def test_topic_matching_and_stage(self):
        items=suggest_guides(report("Explain architecture and trade-offs","Discuss leadership"),"senior")
        self.assertEqual([item["id"] for item in items],["architecture-tradeoffs","leadership-ownership"])
        self.assertTrue(all(item["basis"]=="feedback_topic" for item in items))
        student=suggest_guides(report("Explain architecture","Discuss leadership"),"student")
        self.assertNotIn("architecture-tradeoffs",[item["id"] for item in student])
        self.assertEqual(student[0]["basis"],"career_stage")
    def test_no_duplicate_and_bounded(self):
        items=suggest_guides(report("Structure examples","Testing","Architecture","Leadership","Ask questions"),"senior")
        self.assertEqual(len(items),3)
        self.assertEqual(len({item["id"] for item in items}),3)
    def test_fallback_not_described_as_feedback_match(self):
        items=suggest_guides(report(),"student")
        self.assertEqual(len(items),2)
        self.assertEqual({item["basis"] for item in items},{"career_stage","general_practice"})
    def test_fixed_catalogue_and_safe_links(self):
        items=suggest_guides(report("https://evil.invalid/<script> testing"),"entry")
        self.assertTrue(all(item["id"] in GUIDES for item in items))
        self.assertNotIn("evil.invalid",str(items))
        template=(Path(__file__).resolve().parents[1]/"app/templates/learning.html").read_text(encoding="utf-8")
        for key in GUIDES:self.assertEqual(template.count(f'id="{key}"'),1,key)
