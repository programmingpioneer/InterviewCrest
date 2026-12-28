import io
import json
import unittest
import uuid
import httpx
from PIL import Image
from app.integrations.staging_mail import BrevoStagingMailer, MailDeliveryError
from app.integrations.staging_media import StagingMediaStore, MediaError

FIXTURE_OWNER = "ab"*16
FIXTURE_OTHER = "cd"*16

class StagingMailTests(unittest.TestCase):
    def mailer(self, handler):
        client = httpx.Client(transport=httpx.MockTransport(handler))
        self.addCleanup(client.close)
        return BrevoStagingMailer("fixture-secret-key", "sender@example.com",
            "https://stage.example.com", ["owner@example.com"], client=client)

    def test_verification_real_api_payload_through_fake_transport(self):
        def handler(request):
            self.assertEqual(str(request.url), "https://api.brevo.com/v3/smtp/email")
            self.assertEqual(request.headers["api-key"], "fixture-secret-key")
            payload = json.loads(request.content)
            self.assertEqual(payload["to"], [{"email":"owner@example.com"}])
            self.assertEqual(payload["sender"]["email"], "sender@example.com")
            self.assertIn("012345", payload["textContent"])
            self.assertEqual(payload["headers"]["IdempotencyKey"], "fixture-message-1")
            return httpx.Response(201,json={"messageId":"accepted-fixture"})
        mailer = self.mailer(handler)
        self.assertNotIn("fixture-secret-key", repr(mailer))
        self.assertEqual(mailer.send("verification","owner@example.com","012345","fixture-message-1"),"accepted-fixture")

    def test_password_reset_uses_fragment_and_no_tracking(self):
        def handler(request):
            payload = json.loads(request.content)
            self.assertIn("https://stage.example.com/reset-password#token=fixture_token",payload["textContent"])
            self.assertNotIn("?token", payload["textContent"])
            self.assertIn("15 minutes",payload["textContent"])
            return httpx.Response(201,json={"messageId":"accepted"})
        self.mailer(handler).send("password_reset","owner@example.com","fixture_token","fixture-message-2")

    def test_unapproved_recipient_and_bad_input_make_no_request(self):
        mailer = self.mailer(lambda _: self.fail("unexpected request"))
        for purpose,recipient,value in [("verification","unknown@example.com","123456"),
               ("verification","owner@example.com","not-code"),
               ("unknown","owner@example.com","123456")]:
            with self.assertRaises(MailDeliveryError):
                mailer.send(purpose,recipient,value,"fixture-message-1")

    def test_provider_failures_are_redacted_and_retry_classified(self):
        for status,retry in [(429,True),(503,True),(400,False),(401,False)]:
            with self.subTest(status=status):
                m=self.mailer(lambda _:httpx.Response(status,text="fixture-secret-key: 012345"))
                with self.assertRaises(MailDeliveryError) as caught:
                    m.send("verification","owner@example.com","012345","fixture-message-1")
                self.assertEqual(caught.exception.retryable,retry)
                self.assertNotIn("012345",str(caught.exception))
                self.assertNotIn("fixture-secret-key",str(caught.exception))
        def timeout(req):
            raise httpx.ReadTimeout("fixture-secret-key",request=req)
        with self.assertRaises(MailDeliveryError) as caught:
            self.mailer(timeout).send("verification","owner@example.com","012345","fixture-message-1")
        self.assertTrue(caught.exception.retryable)
        self.assertNotIn("fixture-secret-key",str(caught.exception))

class MemoryS3:
    def __init__(self): self.objects = {}
    def put_object(self, **kw):
        self.objects[kw["Key"]] = kw
    def get_object(self, **kw):
        obj=self.objects[kw["Key"]]
        return {"Body":io.BytesIO(obj["Body"]), "ContentLength":len(obj["Body"]),"ContentType":obj["ContentType"]}
    def delete_object(self, **kw):
        self.objects.pop(kw["Key"], None)

class StagingMediaTests(unittest.TestCase):
    def setUp(self):
        self.client=MemoryS3()
        self.store=StagingMediaStore(self.client,"interviewcrest-staging-media")
        output=io.BytesIO()
        Image.new("RGB",(8,8),"blue").save(output,"WEBP")
        self.data=output.getvalue()

    def test_private_versioned_upload_read_delete(self):
        first=self.store.put(FIXTURE_OWNER,"avatar",self.data)
        second=self.store.put(FIXTURE_OWNER,"avatar",self.data)
        self.assertNotEqual(first.key,second.key)
        self.assertTrue(first.key.startswith("profile/"+FIXTURE_OWNER+"/avatar/"))
        self.assertEqual(self.store.get(FIXTURE_OWNER,"avatar",first),self.data)
        self.assertEqual(self.client.objects[first.key]["CacheControl"],"private, no-store")
        self.assertNotIn("ACL",self.client.objects[first.key])
        self.store.delete(FIXTURE_OWNER,"avatar",first)
        self.assertNotIn(first.key,self.client.objects)
        self.assertIn(second.key,self.client.objects)

    def test_cross_owner_and_kind_denied_without_request(self):
        ref=self.store.put(FIXTURE_OWNER,"avatar",self.data)
        for owner,kind in [(FIXTURE_OTHER,"avatar"),(FIXTURE_OWNER,"cover")]:
            with self.assertRaises(MediaError): self.store.get(owner,kind,ref)
            with self.assertRaises(MediaError): self.store.delete(owner,kind,ref)
        self.assertIn(ref.key,self.client.objects)

    def test_reject_non_webp_and_oversize(self):
        for data in [b"not image",b"x"*(512*1024+1)]:
            with self.assertRaises(MediaError):
                self.store.put(FIXTURE_OWNER,"avatar",data)
        self.assertFalse(self.client.objects)

    def test_integrity_failure_redacted(self):
        ref=self.store.put(FIXTURE_OWNER,"cover",self.data)
        self.client.objects[ref.key]["Body"] = b"x"*len(self.data)
        with self.assertRaises(MediaError): self.store.get(FIXTURE_OWNER,"cover",ref)

if __name__ == "__main__":
    unittest.main()
