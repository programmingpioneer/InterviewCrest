import unittest
from fastapi.testclient import TestClient
from app.web import app

class FeedbackPageTests(unittest.TestCase):
    def test_public_feedback(self):
        with TestClient(app) as c:
            r=c.get("/feedback")
            self.assertEqual(r.status_code,200)
            self.assertIn('id="feedback-page"',r.text)
            self.assertEqual(r.text.count('data-fb-role='),4)
            self.assertIn("67",r.text)
            self.assertIn("2 of 3 criteria",r.text)
            self.assertIn("COUNT(*) counts every row.",r.text)
            self.assertIn("11-section",r.text)
            self.assertNotIn("Gaze Lock",r.text)
            self.assertNotIn("35% WEIGHT",r.text)
            self.assertNotIn("cdn.tailwindcss.com",r.text)
            self.assertIn('href="/guest/history"',r.text)
            self.assertIn('href="/feedback"',c.get("/").text)
