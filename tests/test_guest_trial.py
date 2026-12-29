"""One anonymous trial per browser, real account authentication and durable quota."""
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from tests import test_guest_security_readiness as fx


class GuestTrialTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,{"IC_GUEST_TRIAL_LIMIT":"1",
            "IC_CLOUD_ACCESS_MODE":"login","IC_BETA_ACCESS_CODE":""})
        env.start()
        self.addCleanup(env.stop)
        self.fixture=fx.GuestSecurityReadiness()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.client=self.fixture.owner
        self.client.get("/guest/setup")

    def start(self,client=None,payload=None):
        client=client or self.client
        return client.post(fx.API,headers=fx.WRITE,json=payload or self.fixture.payload())

    def test_one_guest_trial_and_idempotent_retry_then_verified_login(self):
        data=self.fixture.payload()
        first=self.start(payload=data)
        self.assertEqual(first.status_code,201)
        repeat=self.start(payload=data)
        self.assertEqual(repeat.status_code,201)
        self.assertEqual(repeat.json()["url"],first.json()["url"])
        second=self.start()
        self.assertEqual(second.status_code,401)
        self.assertEqual(second.json(),{"error":"guest_trial_used"})
        setup=self.client.get("/guest/setup")
        self.assertIn("Your free interview is used",setup.text)
        self.fixture.account(self.client,"trial-owner")
        self.assertEqual(self.start().status_code,201)
        self.assertEqual(self.start().status_code,201)

    def test_cancelled_empty_trial_keeps_no_report_and_no_second_trial(self):
        first=self.start()
        self.assertEqual(first.status_code,201)
        sid=first.json()["url"].rsplit("/",1)[-1]
        finish=self.client.post(fx.API+"/"+sid+"/finish",headers=fx.WRITE,json={})
        self.assertEqual(finish.status_code,200)
        self.assertTrue(finish.json()["cancelled"])
        self.assertEqual(self.client.get(fx.API+"/"+sid).status_code,404)
        self.assertEqual(self.start().status_code,401)

    def test_trial_survives_new_guest_ownership_cookie(self):
        self.assertEqual(self.start().status_code,201)
        self.client.cookies.delete("ic_guest")
        self.client.get("/guest/setup")
        self.assertEqual(self.start().status_code,401)

    def test_replacing_only_trial_cookie_cannot_bypass_existing_guest_session(self):
        self.assertEqual(self.start().status_code,201)
        self.client.cookies.delete("ic_guest_trial")
        self.client.get("/guest/setup")
        self.assertEqual(self.start().status_code,401)

    def test_invalid_setup_does_not_spend_trial(self):
        bad=self.fixture.payload();bad["role"]=999999
        self.assertEqual(self.start(payload=bad).status_code,422)
        self.assertEqual(self.start().status_code,201)

    def test_concurrent_attempts_cannot_spend_two_trials(self):
        clients=[self.fixture.client(),self.fixture.client()]
        for client in clients:
            for name,value in self.client.cookies.items():
                client.cookies.set(name,value)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(self.start,clients))
        self.assertEqual(sorted(r.status_code for r in results),[201,401])
        self.assertEqual(next(r.json() for r in results if r.status_code==401),
                         {"error":"guest_trial_used"})

    def test_cookie_policy_discloses_anonymous_trial_marker(self):
        page=self.client.get("/cookies")
        self.assertEqual(page.status_code,200)
        self.assertIn("free interview",page.text)
        self.assertIn("up to 365 days",page.text)
        self.assertIn("not used for cross-site tracking",page.text)

    def test_trial_cookie_is_signed_and_secure(self):
        response=self.fixture.client().get("/guest/setup")
        cookie=next(value for value in response.headers.get_list("set-cookie")
                    if value.startswith("ic_guest_trial="))
        self.assertIn("HttpOnly",cookie)
        self.assertIn("Secure",cookie)
        self.assertIn("SameSite=strict",cookie)
        self.assertNotIn("Domain=",cookie)
        self.client.cookies.delete("ic_guest_trial")
        self.client.cookies.set("ic_guest_trial","invalid")
        self.assertEqual(self.start().status_code,409)

if __name__=="__main__":
    unittest.main()
