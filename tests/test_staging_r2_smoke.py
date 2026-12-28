import unittest
from unittest.mock import patch
from scripts.staging_r2_smoke import smoke_test, BUCKET, ENDPOINT, StagingR2Error

class FakeR2:
    def __init__(self): self.objects={}; self.requests=[]
    def head_bucket(self,**kw): self.requests.append(kw)
    def put_object(self,**kw): self.objects[kw["Key"]]=kw;self.requests.append({"Bucket":kw["Bucket"]})
    def get_object(self,**kw):
        import io
        v=self.objects[kw["Key"]];return {"Body":io.BytesIO(v["Body"]),"ContentLength":len(v["Body"]),"ContentType":v["ContentType"]}
    def delete_object(self,**kw): self.objects.pop(kw["Key"],None)
    def list_objects_v2(self,**kw):
        self.requests.append({"Bucket":kw["Bucket"]})
        return {"KeyCount":len([k for k in self.objects if k.startswith(kw["Prefix"])])}

class StagingR2SmokeTests(unittest.TestCase):
    def test_small_private_roundtrip_and_cleanup(self):
        s3=FakeR2(); result=smoke_test(s3)
        self.assertGreater(result["bytes"],0)
        self.assertLess(result["bytes"],4096)
        self.assertTrue(result["deleted"])
        self.assertFalse(s3.objects)
        self.assertTrue(all(r["Bucket"]==BUCKET for r in s3.requests))

    def test_failed_read_still_cleans_synthetic_object(self):
        s3=FakeR2()
        with patch.object(s3,"get_object",side_effect=RuntimeError("fixture-secret")):
            with self.assertRaises(StagingR2Error) as caught:smoke_test(s3)
        self.assertFalse(s3.objects)
        self.assertNotIn("fixture-secret",str(caught.exception))
