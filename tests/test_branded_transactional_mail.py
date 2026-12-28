import json
import unittest
from html.parser import HTMLParser
from pathlib import Path
import httpx
from app.integrations.staging_mail import BrevoStagingMailer, MailDeliveryError


class BrandedMailTests(unittest.TestCase):
    def payload(self, purpose, value, *, synthetic=False):
        captured = []
        def handler(request):
            captured.append(json.loads(request.content))
            return httpx.Response(201, json={"messageId": "fixture"})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            m = BrevoStagingMailer("fixture-key", "sender@example.com",
                "https://stage.example.com", ["owner@example.com"], client=client)
            m.send(purpose, "owner@example.com", value, "fixture-id", synthetic=synthetic)
        self.assertEqual(len(captured), 1)
        return captured[0]

    def test_security_messages_include_branded_responsive_html_and_text(self):
        for purpose, value, heading in [
            ("verification", "012345", "Verify your email"),
            ("password_reset", "reset_fixture", "Reset your password"),
            ("account_deletion", "987654", "Confirm account deletion request")]:
            with self.subTest(purpose=purpose):
                p = self.payload(purpose, value, synthetic=True)
                h = p.get("htmlContent", "")
                self.assertIn(heading, h)
                self.assertIn(value, p["textContent"])
                self.assertIn("Email preview", h)
                self.assertIn('alt="InterviewCrest"', h)
                self.assertIn('max-width:600px', h)
                self.assertIn('role="presentation"', h)
                self.assertNotIn(value, p["subject"])
                self.assertNotIn("<script", h.lower())
                self.assertNotIn("http://", h)
                self.assertNotIn("unsubscribe", h.lower())

    def test_welcome_is_separate_and_not_a_security_challenge(self):
        p = self.payload("welcome", "")
        self.assertIn("Welcome to InterviewCrest", p["subject"])
        self.assertIn("https://stage.example.com/guest/setup", p["htmlContent"])
        self.assertIn("https://stage.example.com/guest/setup", p["textContent"])
        self.assertNotIn("expires", p["textContent"])
        self.assertNotIn("Email preview", p["htmlContent"])
        self.assertNotIn("Staging test only", p["htmlContent"])

    def test_reset_link_fragment_and_brand_asset_are_first_party(self):
        p = self.payload("password_reset", "fixture_token")
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.links=[]
            def handle_starttag(self, tag, attrs):
                attrs=dict(attrs)
                for key in ("href", "src"):
                    if key in attrs:
                        self.links.append(attrs[key])
        parser=Links()
        parser.feed(p["htmlContent"])
        self.assertIn("https://stage.example.com/reset-password#token=fixture_token", parser.links)
        self.assertTrue(all(x.startswith("https://stage.example.com/") for x in parser.links))
        self.assertIn("https://stage.example.com/v2-static/interviewcrest-email-logo.jpg", parser.links)
        self.assertTrue(Path("app/static/interviewcrest-email-logo.jpg").is_file())

    def test_welcome_rejects_unexpected_payload(self):
        with self.assertRaises(MailDeliveryError):
            self.payload("welcome", "<script>alert(1)</script>")


    def test_stitch_email_order_and_truthful_security_copy(self):
        for purpose, value, label in (("verification", "012345", "VERIFICATION CODE"),
                                      ("account_deletion", "987654", "DELETION CONFIRMATION OTP")):
            with self.subTest(purpose=purpose):
                p = self.payload(purpose, value)
                h = p["htmlContent"]
                self.assertIn(label, h)
                self.assertEqual(h.count('class="otp-digit"'), 6)
                self.assertIn("10 minutes", h)
                self.assertIn(value, h)
                self.assertNotIn(value, p["subject"])
                self.assertNotIn("Lahore", h)
                self.assertNotIn("Amina", h)
                self.assertNotIn("6 runs", h)
        reset = self.payload("password_reset", "reset_fixture")
        self.assertIn("Button not working? Copy this link:", reset["htmlContent"])
        self.assertIn("15 minutes", reset["htmlContent"])
        welcome = self.payload("welcome", "")
        self.assertLess(welcome["htmlContent"].index("Choose Role"), welcome["htmlContent"].index("Start practising"))
        self.assertIn("https://stage.example.com/interview/devices", welcome["htmlContent"])
        self.assertNotIn("Live Camera Active", welcome["htmlContent"])
