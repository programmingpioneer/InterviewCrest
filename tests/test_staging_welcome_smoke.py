import unittest,json,httpx
from scripts.staging_welcome_smoke import send_single_welcome,SENDER,RECIPIENT

class WelcomeSmokeTests(unittest.TestCase):
    def test_only_one_synthetic_branded_mail_with_no_live_cta(self):
        sent=[]
        def handler(request):
            sent.append(json.loads(request.content))
            return httpx.Response(201,json={"messageId":"test-accepted"})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            self.assertEqual(send_single_welcome("fixture-key",client=client),"test-accepted")
        self.assertEqual(len(sent),1)
        p=sent[0]
        self.assertEqual(p["to"],[{"email":RECIPIENT}])
        self.assertEqual(p["sender"]["email"],SENDER)
        self.assertEqual(p["subject"],"Welcome to InterviewCrest")
        self.assertIn("Email preview",p["htmlContent"])
        self.assertNotIn("Staging test only",p["htmlContent"])
        self.assertNotIn("<img",p["htmlContent"].lower())
        self.assertIn("Welcome aboard",p["htmlContent"])
        self.assertLess(p["htmlContent"].index("Choose Role"),p["htmlContent"].index("Start practising"))
        self.assertIn('href="#preview-only"',p["htmlContent"])
        self.assertNotIn("https://staging.example.invalid",p["htmlContent"])
        self.assertNotIn("https://staging.example.invalid",p["textContent"])
