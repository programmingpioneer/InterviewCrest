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
