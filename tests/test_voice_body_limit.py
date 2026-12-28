"""Exercise the ASGI boundary without relying on a client-generated Content-Length."""
import unittest
from app.core.http_security import SmallJsonBodyMiddleware

BASE="/api/v1/guest-interviews/"+"a"*32+"/voice/transcribe"
CAP=4*1024*1024+64*1024
MP=b"multipart/form-data; boundary=synthetic"

class VoiceBodyLimitTests(unittest.IsolatedAsyncioTestCase):
    async def request(self,path=BASE,method="POST",ctype=MP,length=None,chunks=None):
        seen=[];sent=[];calls=0
        async def downstream(scope,receive,send):
            event=await receive()
            seen.append(len(event["body"]))
            await send({"type":"http.response.start","status":204,"headers":[]})
            await send({"type":"http.response.body","body":b""})
        chunks=chunks or [b"x"*32769]
        headers=[(b"content-type",ctype)]
        if length is not None:headers.append((b"content-length",str(length).encode()))
        async def receive():
            nonlocal calls
            chunk=chunks[calls];calls+=1
            return {"type":"http.request","body":chunk,"more_body":calls<len(chunks)}
        async def send(event):sent.append(event)
        scope={"type":"http","path":path,"method":method,"headers":headers}
        await SmallJsonBodyMiddleware(downstream)(scope,receive,send)
        return sent[0]["status"],seen,calls
    async def test_exact_multipart_route_allows_large_body(self):
        status,seen,calls=await self.request(chunks=[b"x"*CAP])
        self.assertEqual((status,seen,calls),(204,[CAP],1))
    async def test_stream_overflow_aborts_even_when_length_missing_or_false(self):
        for length in (None,10):
            status,seen,calls=await self.request(length=length,chunks=[b"x"*(1024*1024)]*4+[b"x"*65537,b"unread"])
            self.assertEqual((status,seen,calls),(413,[],5))
    async def test_declared_overflow_does_not_read(self):
        self.assertEqual(await self.request(length=CAP+1),(413,[],0))
    async def test_normal_limit_for_non_voice_routes_and_lookalikes(self):
        for path in ("/api/v1/auth/login",BASE+"-extra",BASE+"/anything",BASE.replace("a"*32,"invalid")):
            with self.subTest(path=path):
                self.assertEqual(await self.request(path=path),(413,[],1))
        for method in ("GET","PUT"):
            with self.subTest(method=method):
                self.assertEqual(await self.request(method=method),(413,[],1))
    async def test_wrong_content_type_small_415_large_413(self):
        self.assertEqual(await self.request(ctype=b"application/json",chunks=[b"{}"]),(415,[],1))
        self.assertEqual(await self.request(ctype=b"multipart/form-data-extra"),(413,[],1))
    async def test_image_exceptions_unchanged(self):
        for kind in ("avatar","cover"):
            self.assertEqual(await self.request(path="/api/v1/auth/workspace-image/"+kind,ctype=b"application/octet-stream"),(204,[32769],1))
