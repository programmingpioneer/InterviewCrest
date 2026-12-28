import unittest
from fastapi.testclient import TestClient
from app.web import app

class CapabilitiesPageTests(unittest.TestCase):
    def test_source_screen_real_links_and_reference_example(self):
        with TestClient(app) as c:
            r=c.get("/features");self.assertEqual(r.status_code,200)
            html=r.text
            self.assertIn('id="capabilities-page"',html)
            self.assertEqual(html.count('data-agent="'),4)
            for duration in (60,300,900):self.assertIn(f'/guest/setup?duration={duration}',html)
            self.assertIn("67 / 100",html)
            self.assertNotIn("Camera required",html)
            self.assertNotIn("35% Weight",html)
            self.assertNotIn("Gaze Stability",html)
            self.assertNotIn("amina.tariq",html)
            self.assertNotIn("cdn.tailwindcss.com",html)
            self.assertIn('href="/feedback"',html)
            self.assertIn("/v2-static/stitch-capabilities.js",html)
