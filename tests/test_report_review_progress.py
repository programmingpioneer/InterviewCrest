"""Report status is evidence-based and private; no live providers are used."""
import unittest
from datetime import timedelta
from app.db.models import GuestInterview, utcnow
from app.modules.interviews import guest
from tests import test_fast_interview as fast
from tests import test_guest_security_readiness as fx


class ReportProgressTests(unittest.TestCase):
    setUp = fast.FastInterviewTests.setUp
    start = fast.FastInterviewTests.start
    answer = fast.FastInterviewTests.answer
    state = fast.FastInterviewTests.state
    recover = fast.FastInterviewTests.recover

    def finish_two(self):
        self.start()
        for i in range(2):
            self.assertEqual(self.answer(i).status_code, 200)
        self.assertEqual(self.client.post(self.path+"/finish", headers=fx.WRITE, json={}).status_code, 200)

    def status(self):
        return self.client.get(self.path).json()["report_review"]

    def test_pending_to_complete_and_claimed_report(self):
        self.finish_two()
        self.assertEqual(self.status(), {"total":2,"pending":2,"complete":0,"fallback":0,"reference_only":0,"resolved":0,"status":"pending"})
        page=self.client.get(f"/guest/score/{self.sid}")
        self.assertIn('0 of 2 answers resolved', page.text)
        self.assertIn('aria-label="Answer review progress"', page.text)
        self.assertEqual(self.fixture.outsider.get(self.path).status_code,404)
        self.fixture.account(self.client,"report-owner")
        self.assertEqual(self.client.post(self.path+"/claim",headers=fx.WRITE,json={}).status_code,200)
        report=self.client.get(f"/guest/report/{self.sid}").text
        self.assertIn('0 of 2 answers resolved',report)
        self.assertIn('Extra review pending',report)
        self.assertIn('I checked the records and verified the result.',report)
        self.recover()
        self.assertEqual(self.status(), {"total":2,"pending":0,"complete":2,"fallback":0,"reference_only":0,"resolved":2,"status":"ready"})
        page=self.client.get(f"/guest/report/{self.sid}")
        self.assertIn('2 of 2 answers resolved',page.text)
        self.assertIn('2 extra reviews completed',page.text)
        self.assertIn('Extra review completed',page.text)
        self.assertIn('Explain the result.',page.text)

    def test_expired_and_fallback_are_not_claimed_as_completed_ai(self):
        self.finish_two()
        with self.factory.begin() as db:
            item=db.get(GuestInterview,self.sid)
            state=guest.state_of(item)
            guest.finish_review(state["answers"][0],"complete")
            state["answers"][1]["review_job_until"]=(utcnow()-timedelta(seconds=1)).isoformat()
            item.state=guest.encoded(state)
            item.revision+=1
        self.assertEqual(self.status(), {"total":2,"pending":0,"complete":1,"fallback":1,"reference_only":0,"resolved":2,"status":"partial"})
        page=self.client.get(f"/guest/score/{self.sid}")
        self.assertIn('1 extra review unavailable',page.text)
        self.assertIn('Saved evidence remains available',page.text)

    def test_no_consent_keeps_reference_only_feedback_available(self):
        self.start(cloud=True,consent=False)
        self.assertEqual(self.answer(0).status_code,200)
        self.client.post(self.path+"/finish",headers=fx.WRITE,json={})
        self.assertEqual(self.status()["reference_only"],1)
        self.assertEqual(self.status()["fallback"],0)
        self.assertEqual(self.status()["complete"],0)
        self.assertEqual(self.agent.calls,[])
