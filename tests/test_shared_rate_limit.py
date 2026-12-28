import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from app.db.models import Base, RateLimitBucket
from app.core.shared_rate_limit import SharedRateLimiter

class SharedRateLimitTests(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory();self.addCleanup(folder.cleanup)
        url="sqlite:///"+(Path(folder.name)/"shared.sqlite").as_posix()
        self.a=create_engine(url);self.b=create_engine(url)
        self.addCleanup(self.a.dispose);self.addCleanup(self.b.dispose)
        Base.metadata.create_all(self.a)
        self.sa=sessionmaker(self.a);self.sb=sessionmaker(self.b)
        self.now=120
        self.secret=bytes(range(32))
    def limiter(self,factory,namespace="auth"):
        return SharedRateLimiter(factory,self.secret,namespace,clock=lambda:self.now)
    def test_shared_limit_survives_new_instance_and_process_connections(self):
        a=self.limiter(self.sa);b=self.limiter(self.sb)
        self.assertTrue(a.allow(("login","owner@example.com"),2,60))
        self.assertTrue(b.allow(("login","owner@example.com"),2,60))
        self.assertFalse(self.limiter(self.sb).allow(("login","owner@example.com"),2,60))
        self.assertTrue(self.limiter(self.sb,"guest").allow(("login","owner@example.com"),2,60))
        with self.sa() as db:
            rows=db.scalars(select(RateLimitBucket)).all()
            self.assertEqual(len(rows),2)
            self.assertTrue(all(len(r.bucket_id)==64 for r in rows))
            self.assertNotIn("owner@example.com",repr(rows[0].bucket_id))
        self.now=180
        self.assertTrue(b.allow(("login","owner@example.com"),2,60))
    def test_concurrent_cross_instance_requests_never_exceed_quota(self):
        a,b=self.limiter(self.sa),self.limiter(self.sb)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda i:(a if i%2 else b).allow("same",5,60),range(40)))
        self.assertEqual(sum(results),5)
    def test_policy_limit_change_does_not_reset_usage(self):
        a=self.limiter(self.sa)
        self.assertTrue(a.allow("same",5,60))
        self.assertFalse(self.limiter(self.sb).allow("same",1,60))
    def test_cleanup_is_bounded_and_preserves_active_windows(self):
        a=self.limiter(self.sa)
        for i in range(3):self.assertTrue(a.allow(str(i),1,60))
        self.now=181
        self.assertTrue(a.allow("new",1,60))
        self.assertEqual(a.cleanup_expired(batch_size=2),2)
        self.assertEqual(a.cleanup_expired(batch_size=2),1)
        self.assertFalse(a.allow("new",1,60))
    def test_database_unavailable_denies_not_local_fallback(self):
        empty=create_engine("sqlite:///:memory:");self.addCleanup(empty.dispose)
        self.assertFalse(self.limiter(sessionmaker(empty)).allow("a",1,60))
    def test_invalid_policy_is_rejected(self):
        a=self.limiter(self.sa)
        for limit,window in [(0,60),(2,0),(2,-1),(2,2.5)]:
            with self.assertRaises(ValueError):a.allow("a",limit,window)
