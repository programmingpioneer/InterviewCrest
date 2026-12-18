import unittest
from concurrent.futures import ThreadPoolExecutor
from app.core.rate_limit import LocalRateLimiter

class RateLimitTests(unittest.TestCase):
    def test_window(self):
        now=[0]
        limiter=LocalRateLimiter(clock=lambda:now[0])
        self.assertTrue(limiter.allow("login:a",2,60))
        self.assertTrue(limiter.allow("login:a",2,60))
        self.assertFalse(limiter.allow("login:a",2,60))
        self.assertTrue(limiter.allow("login:b",2,60))
        now[0]=60
        self.assertTrue(limiter.allow("login:a",2,60))
    def test_capacity(self):
        now=[0]
        limiter=LocalRateLimiter(max_keys=1,clock=lambda:now[0])
        self.assertTrue(limiter.allow("a",1,10))
        self.assertFalse(limiter.allow("b",1,10))
        now[0]=11
        self.assertTrue(limiter.allow("b",1,10))
    def test_concurrent(self):
        limiter=LocalRateLimiter()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:limiter.allow("same",5,60),range(40)))
        self.assertEqual(sum(results),5)
