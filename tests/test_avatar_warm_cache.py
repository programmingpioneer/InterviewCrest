from tests import test_staging_workspace_media as fixture
import unittest,time
class AvatarWarmCacheTest(unittest.TestCase):
    setUp=fixture.WorkspaceMediaTests.setUp
    upload=fixture.WorkspaceMediaTests.upload
    def test_authenticated_warm_avatar_skips_s3_but_rechecks_active_pointer(self):
        calls=[]
        real=self.s3.get_object
        def delayed(**kw):
            calls.append(1);time.sleep(.2);return real(**kw)
        self.s3.get_object=delayed
        self.assertEqual(self.upload("blue").status_code,200)
        t=time.perf_counter();cold=self.client.get(fixture.PATH);cold_ms=(time.perf_counter()-t)*1000
        t=time.perf_counter();warm=self.client.get(fixture.PATH);warm_ms=(time.perf_counter()-t)*1000
        self.assertEqual(cold.content,warm.content)
        self.assertEqual(warm.headers["cache-control"],"no-store")
        self.assertEqual(len(calls),1,"Warm read must skip R2")
        self.assertLess(warm_ms,cold_ms-100)
        self.client.cookies.set("ic_session","second")
        self.assertEqual(self.client.get(fixture.PATH).status_code,404)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(fixture.PATH).status_code,401)
        self.client.cookies.set("ic_session","first")
        self.assertEqual(self.upload("red").status_code,200)
        self.assertNotEqual(self.client.get(fixture.PATH).content,cold.content)
        self.assertEqual(len(calls),2)
        self.assertEqual(self.client.delete(fixture.PATH,headers={"Origin":fixture.BASE}).status_code,200)
        self.assertEqual(self.client.get(fixture.PATH).status_code,404)
        print(f"Avatar fake 200ms R2 latency: cold {cold_ms:.1f}ms, warm {warm_ms:.1f}ms")
