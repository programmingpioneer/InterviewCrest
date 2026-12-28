from uuid import uuid4
import unittest
import test_personal_learning as fixtures

class VoicePlan(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.PersonalLearningTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.login(3)
        self.client=self.f.client

    def create(self,**extra):
        return self.client.post("/api/v1/interviews",json=dict(category_id=1,level="entry",language="en",**extra),
            headers={**fixtures.ORIGIN,"Idempotency-Key":str(uuid4())})

    def test_topic_start_and_source(self):
        key="software-engineering/encapsulation"
        r=self.create(topic=key)
        self.assertEqual(r.status_code,201,r.text)
        url="/api/v1/interviews/"+str(r.json()["id"])
        turn=self.client.post(url+"/start",headers=fixtures.ORIGIN).json()["turns"][0]
        from app.modules.learning.practice import PRACTICE
        self.assertEqual(turn["content"], PRACTICE[key][0][0])
        self.assertEqual(self.client.get(url).json()["sources"],[key])

    def test_role_practice_uses_matching_guides(self):
        r=self.create(practice="role")
        self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(len(r.json()["sources"]),3)
        self.assertTrue(all(k.startswith("software-engineering/") for k in r.json()["sources"]))

    def test_role_question_supplies_the_scenario(self):
        r=self.create(practice="role")
        url="/api/v1/interviews/"+str(r.json()["id"])
        question=self.client.post(url+"/start",headers=fixtures.ORIGIN).json()["turns"][0]["content"]
        self.assertIn("ten seats",question)

    def test_unconfigured_ai_does_not_claim_generation(self):
        from unittest.mock import patch
        with patch.dict("os.environ",{"IC_OLLAMA_MODEL":""}):
            r=self.create(practice="role",generate=True)
            self.assertEqual(r.status_code,503,r.text)
