import json
import unittest
import httpx
from scripts.staging_brevo_smoke import send_single_test, SENDER, RECIPIENT

class StagingBrevoSmokeTests(unittest.TestCase):
    def test_one_explicit_synthetic_delivery_to_owner(self):
        requests=[]
        def handle(request):
            requests.append(request)
            payload=json.loads(request.content)
            self.assertEqual(payload["sender"]["email"],SENDER)
            self.assertEqual(payload["to"],[{"email":RECIPIENT}])
            self.assertEqual(payload["subject"],"Verify your InterviewCrest account")
            self.assertRegex(payload["textContent"],r"Your code is [0-9]{6}")
            self.assertIn("Email preview",payload["textContent"])
            return httpx.Response(201,json={"messageId":"accepted-fixture"})
        with httpx.Client(transport=httpx.MockTransport(handle)) as client:
            self.assertEqual(send_single_test("fixture-key",client=client),"accepted-fixture")
        self.assertEqual(len(requests),1)
