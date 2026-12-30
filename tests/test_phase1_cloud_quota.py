import unittest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.models import Base, RateLimitBucket
from app.core.shared_rate_limit import SharedRateLimiter


class DurableCloudQuota(unittest.TestCase):
    def setUp(self):
        engine=create_engine("sqlite://")
        Base.metadata.create_all(engine)
        self.addCleanup(engine.dispose)
        self.factory=sessionmaker(engine)
        self.limit=SharedRateLimiter(self.factory,b"x"*32,"mock-cloud-quota",clock=lambda:1000)

    def test_weighted_atomic_reservation(self):
        self.assertTrue(self.limit.reserve_many([("g",2,86400,1),("tok",100,86400,60)]))
        self.assertFalse(self.limit.reserve_many([("g",2,86400,1),("tok",100,86400,60)]))
        self.assertTrue(self.limit.reserve_many([("g",2,86400,1),("tok",100,86400,40)]))
        self.assertFalse(self.limit.reserve_many([("g",2,86400,1)]))
        with self.factory() as db:
            counts=sorted(row.count for row in db.query(RateLimitBucket).all())
            self.assertEqual(counts,[2,100])

    def test_fail_closed_missing_storage(self):
        self.limit._factory=lambda:None
        self.assertFalse(self.limit.reserve_many([("g",2,86400,1)]))

    def test_configured_maximum_and_invalid_limits_fail_closed(self):
        import os
        from unittest.mock import patch
        from app.integrations.guest_agents import build_cloud_quota
        for key,value in (
            ("IC_LLM_GROQ_DAILY_REQUESTS","81"),
            ("IC_LLM_GROQ_RPM","9"),
            ("IC_LLM_GROQ_DAILY_TOKENS","150001"),
            ("IC_LLM_GROQ_TPM","6501"),
            ("IC_LLM_GROQ_OWNER_DAILY_REQUESTS","21"),
            ("IC_LLM_GROQ_RPM","0"),
            ("IC_LLM_GROQ_TPM","invalid"),
        ):
            with self.subTest(key=key,value=value),patch.dict(os.environ,{key:value},clear=True):
                quota=build_cloud_quota(self.factory,b"x"*32)
                self.assertFalse(quota("user:1",100))
        with self.factory() as db:
            self.assertEqual(db.query(RateLimitBucket).count(),0)

    def test_valid_low_caps_owner_and_global_are_shared_across_instances(self):
        import os
        from unittest.mock import patch
        from app.integrations.guest_agents import build_cloud_quota
        with patch.dict(os.environ,{"IC_LLM_GROQ_DAILY_REQUESTS":"2","IC_LLM_GROQ_OWNER_DAILY_REQUESTS":"1"},clear=True):
            a=build_cloud_quota(self.factory,b"x"*32)
            b=build_cloud_quota(self.factory,b"x"*32)
            self.assertTrue(a("user:1",100))
            self.assertFalse(b("user:1",100))
            self.assertTrue(b("user:2",100))
            self.assertFalse(a("user:3",100))
