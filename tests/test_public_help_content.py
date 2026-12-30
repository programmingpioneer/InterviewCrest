"""Public help content contracts; no real integrations or data."""
import unittest
from unittest.mock import patch
from tests import test_guest_security_readiness as fixture


class PublicHelpContentTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixture.GuestSecurityReadiness()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.client=self.fixture.owner

    def test_both_device_routes_share_complete_troubleshooting(self):
        for path in ("/interview/devices", "/interview/permissions"):
            with self.subTest(path=path):
                r=self.client.get(path)
                self.assertEqual(r.status_code,200)
                for anchor in ("device-guide","microphone-help","camera-help","speaker-help","browser-permissions","voice-captions-help","connection-help","device-privacy"):
                    self.assertIn('id="'+anchor+'"',r.text)
                for word in ("Bluetooth","Safari","Android","HTTPS","Groq","Check again"):
                    self.assertIn(word,r.text)
                self.assertIn('href="/guest/setup"',r.text)

    def test_current_product_disclosures_and_support(self):
        for path,phrases in {
            "/privacy":("Cloudflare R2","TiDB","Brevo","Google sign-in","usage metadata","24 hours"),
            "/terms":("one free interview","not hiring decisions","quota"),
            "/cookies":("ic_guest_trial","12 hours","24 hours","up to 365 days","Cookie settings"),
            "/contact":("ticket reference","No automatic email","Do not include passwords"),
            "/help":("one free interview","custom job title","Bluetooth","hosted voice"),
            "/about":("practice coaching","custom job title","camera stays"),
        }.items():
            with self.subTest(path=path):
                r=self.client.get(path)
                self.assertEqual(r.status_code,200)
                for phrase in phrases:
                    self.assertIn(phrase.casefold(),r.text.casefold())

    def test_verified_support_alias_and_form_alternative(self):
        # Explicitly test the public default and the opt-out, not a real inbox.
        with patch.dict("os.environ",{}):
            import os
            os.environ.pop("IC_SUPPORT_EMAIL",None)
            for path in ("/contact","/privacy","/terms","/help","/about"):
                with self.subTest(path=path):
                    response=self.client.get(path)
                    self.assertEqual(response.status_code,200)
                    self.assertIn("mailto:interviewcrest-support@programmingpioneer.com",response.text)
            contact=self.client.get("/contact").text
            self.assertIn('id="contact-support-form"',contact)
            self.assertIn("No automatic email confirmation",contact)
        with patch.dict("os.environ",{"IC_SUPPORT_EMAIL":""}):
            for path in ("/contact","/help","/about"):
                self.assertNotIn("mailto:interviewcrest-support@programmingpioneer.com",self.client.get(path).text)
            self.assertIn("Use the support form.",self.client.get("/contact").text)

    def test_advanced_camera_is_live_local_guidance_not_saved_or_scored(self):
        for path in ("/privacy","/help"):
            page=self.client.get(path)
            self.assertEqual(page.status_code,200)
            for phrase in ("MediaPipe","face and shoulder landmarks","not stored","background blur","does not guarantee privacy","Check background noise","on your device","not uploaded or saved"):
                self.assertIn(phrase.casefold(),page.text.casefold())
