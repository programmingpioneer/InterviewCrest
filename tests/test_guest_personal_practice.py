"""Coaching is private, evidence-driven and never changes a saved score."""
import copy
import unittest
from app.modules.interviews.guest_report_view import report_values
from app.modules.interviews.guest_report_details import report_details
from tests.test_guest_progress import state
from tests import test_guest_security_readiness as fx


def goals(s):
    return report_values(s,None,"role=1","test",{})["GOALS_PANEL"]


class PersonalPracticeTests(unittest.TestCase):
    def test_missing_reference_priority_and_example(self):
        s=state(0)
        before=copy.deepcopy(s)
        html=goals(s)
        self.assertIn("Personalized practice plan",html)
        self.assertIn("Server error",html)
        self.assertIn("Practice example (fill in your own details)",html)
        self.assertIn('data-jump-question="1"',html)
        self.assertIn("Next-session target",html)
        self.assertIn("To address Server error, I would",html)
        self.assertEqual(s,before)
        detail=report_details(s,"role=1","test",[])["QUESTIONS_DETAIL"]
        self.assertIn("What to improve",detail)
        self.assertIn("Practice example (fill in your own details)",detail)

    def test_later_gap_prioritized_over_complete_and_planned(self):
        s=state(1)
        s["questions"]*=4
        incomplete=state(0)["answers"][0]
        s["answers"] += [incomplete,dict(text="",skipped=True,coverage=None)]
        html=goals(s)
        self.assertLess(html.index('data-jump-question="2"'),html.index('data-jump-question="3"'))
        self.assertNotIn('data-jump-question="4"',html)
        self.assertIn("No captured answer",html)

    def test_no_answers_has_neutral_plan_without_fake_results(self):
        s=state();s["answers"]=[]
        html=goals(s)
        self.assertIn("No saved answers to personalize",html)
        self.assertNotIn('data-jump-question=',html)
        detail=report_details(s,"role=1","test",[])["QUESTIONS_DETAIL"]
        self.assertIn("Practice guide only",detail)
        self.assertNotIn("What to improve",detail)

    def test_custom_coaching_not_fabricated_score_or_experience(self):
        s=state();s["custom_role"]="Museum Curator"
        s["questions"][0]["checks"]=[]
        s["answers"][0].update(coverage=None,coaching={"next_step":"Explain the reason for your choice."})
        html=goals(s)
        self.assertIn("Explain the reason for your choice.",html)
        self.assertIn("No calibrated competency score",html)
        self.assertNotIn("100 / 100",html)
        self.assertIn("fill in your own details",html)

    def test_escaped_labels_and_skips(self):
        s=state(0);s["answers"][0]["coverage"]["checks"][0]["label"]="<script>unsafe</script>"
        self.assertIn("&lt;script&gt;unsafe&lt;/script&gt;",goals(s))
        self.assertNotIn("<script>unsafe</script>",goals(s))
        s["answers"][0]["skipped"]=True
        self.assertNotIn("Personalized practice plan",goals(s))


class OwnedReportPracticeTests(unittest.TestCase):
    def test_full_report_owner_only_and_no_guest_transcript_leak(self):
        f=fx.GuestSecurityReadiness()
        f.setUp()
        self.addCleanup(f.doCleanups)
        phrase="I used a synthetic comparison for my private example."
        sid,api=f.finish(text=phrase)
        guest=f.owner.get("/guest/score/"+sid)
        self.assertEqual(guest.status_code,200)
        self.assertNotIn(phrase,guest.text)
        self.assertNotIn("Personalized practice plan",guest.text)
        f.account(f.owner,"report-coach")
        self.assertEqual(f.owner.post(api+"/claim",headers=fx.WRITE,json={}).status_code,200)
        report=f.owner.get("/guest/report/"+sid)
        self.assertEqual(report.status_code,200)
        self.assertIn("Personalized practice plan",report.text)
        self.assertIn(phrase,report.text)
        self.assertEqual(f.outsider.get("/guest/report/"+sid,follow_redirects=False).status_code,404)
