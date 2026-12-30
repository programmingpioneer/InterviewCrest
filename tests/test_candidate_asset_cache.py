import unittest
from tests import test_staging_workspace_media as fixture
class CandidateAssetCacheTest(unittest.TestCase):
    setUp=fixture.WorkspaceMediaTests.setUp

    def test_static_freshness_and_private_boundary(self):
        original_bytes=conditional_bytes=0
        for asset in ("guest.js","stitch-navbar-popover.css","ic-lucide-icons.svg","stitch-auth-material-symbols.woff2","profile-stitch-cover.webp"):
            path="/v2-static/"+asset
            fresh=self.client.get(path+"?v=cache-fixture",headers={"Accept-Encoding":"identity"})
            self.assertEqual(fresh.status_code,200)
            self.assertEqual(fresh.headers.get("cache-control"),"public, max-age=3600, must-revalidate")
            self.assertNotIn("immutable",fresh.headers["cache-control"])
            self.assertIn("etag",fresh.headers)
            unchanged=self.client.get(path+"?v=cache-fixture",headers={"If-None-Match":fresh.headers["etag"],"Accept-Encoding":"identity"})
            self.assertEqual(unchanged.status_code,304)
            original_bytes+=len(fresh.content);conditional_bytes+=len(unchanged.content)
            self.assertEqual(unchanged.content,b"")
            self.assertEqual(unchanged.headers["cache-control"],fresh.headers["cache-control"])
            mutable=self.client.get(path)
            self.assertEqual(mutable.headers["cache-control"],"public, max-age=0, must-revalidate")
        for path in ("/","/login","/register","/verify-email","/settings","/profile/me","/api/v1/auth/navbar","/api/v1/auth/me","/api/v1/health","/api/v1/auth/workspace-image/avatar","/v2-static/studio-preview/index.html"):
            r=self.client.get(path,follow_redirects=False,headers={"If-None-Match":fresh.headers["etag"]})
            self.assertEqual(r.headers.get("cache-control"),"no-store",path)
            self.assertNotEqual(r.status_code,304,path)
        self.assertEqual(self.client.get("/v2-static/studio-preview/index.html").status_code,404)
        print(f"5 static assets: initial {original_bytes} bytes, conditional responses {conditional_bytes} body bytes; explicitly versioned assets fresh for 3600s.")


    def test_gzip_text_assets_are_smaller_and_representation_validators_are_distinct(self):
        raw_bytes=wire_bytes=0
        for asset in ("guest.js","stitch-navbar-popover.css","ic-lucide-icons.svg","stitch-home-exact-tailwind.css"):
            path="/v2-static/"+asset+"?v=perf-fixture"
            identity=self.client.get(path,headers={"Accept-Encoding":"identity"})
            compressed=self.client.get(path,headers={"Accept-Encoding":"gzip"})
            self.assertEqual(compressed.status_code,200)
            self.assertEqual(compressed.content,identity.content)
            self.assertEqual(compressed.headers.get("content-encoding"),"gzip")
            self.assertIn("accept-encoding",compressed.headers["vary"].lower())
            self.assertIn("accept-encoding",identity.headers["vary"].lower())
            self.assertNotEqual(compressed.headers["etag"],identity.headers["etag"])
            self.assertEqual(compressed.headers["cache-control"],identity.headers["cache-control"])
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"gzip","If-None-Match":compressed.headers["etag"]}).status_code,304)
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"gzip","If-None-Match":identity.headers["etag"]}).status_code,200)
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"identity","If-None-Match":compressed.headers["etag"]}).status_code,200)
            raw_bytes+=int(identity.headers["content-length"])
            wire_bytes+=int(compressed.headers["content-length"])
        self.assertLess(wire_bytes,raw_bytes*.5)
        print(f"Text asset transfer: {raw_bytes} -> {wire_bytes} bytes (gzip).")


    def test_compression_respects_range_negotiation_and_private_boundaries(self):
        path="/v2-static/guest.js"
        identity=self.client.get(path,headers={"Accept-Encoding":"gzip;q=0, *;q=1"})
        self.assertNotIn("content-encoding",identity.headers)
        ranged=self.client.get(path,headers={"Accept-Encoding":"gzip","Range":"bytes=0-31"})
        self.assertEqual(ranged.status_code,206)
        self.assertEqual(len(ranged.content),32)
        self.assertNotIn("content-encoding",ranged.headers)
        head=self.client.head(path,headers={"Accept-Encoding":"gzip"})
        self.assertEqual(head.status_code,200)
        self.assertEqual(head.content,b"")
        normal=self.client.get(path,headers={"Accept-Encoding":"gzip"})
        self.assertEqual(head.headers.get("content-encoding"),"gzip")
        self.assertEqual(head.headers["content-length"],normal.headers["content-length"])
        self.assertEqual(head.headers["etag"],normal.headers["etag"])
        for path in ("/", "/login", "/profile/me", "/api/v1/auth/navbar",
                     "/v2-static/studio-preview/index.html", "/v2-static/missing.js",
                     "/v2-static/inter-latin-wght-normal.woff2", "/v2-static/profile-stitch-cover.webp"):
            response=self.client.get(path,headers={"Accept-Encoding":"gzip"},follow_redirects=False)
            self.assertNotIn("content-encoding",response.headers,path)


    def test_shared_exact_fonts_use_content_versioned_cache_urls(self):
        import hashlib
        import re
        from pathlib import Path
        css_path=Path(__file__).resolve().parents[1]/"app"/"static"/"stitch-home-exact-fonts.css"
        fonts=set(re.findall(r"url\(['\"]?([^)'\"]+\.woff2(?:\?v=[a-f0-9]+)?)['\"]?\)",css_path.read_text(encoding="utf-8")))
        self.assertGreaterEqual(len(fonts),4)
        for font in fonts:
            name,separator,digest=font.partition("?v=")
            self.assertTrue(separator,font)
            expected=hashlib.sha256((css_path.parent/name).read_bytes()).hexdigest()[:16]
            self.assertEqual(digest,expected,font)
            self.assertEqual(self.client.get("/v2-static/"+font).headers["cache-control"],"public, max-age=3600, must-revalidate")

    def test_changed_asset_invalidates_compressed_cache(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.candidate_static import CandidateStaticFiles
        with TemporaryDirectory() as tmp:
            asset=Path(tmp)/"sample.js"
            asset.write_bytes(b"// first revision\n"*128)
            app=FastAPI()
            app.mount("/assets",CandidateStaticFiles(directory=tmp))
            with TestClient(app) as client:
                before=client.get("/assets/sample.js",headers={"Accept-Encoding":"gzip"})
                self.assertEqual(before.headers["content-encoding"],"gzip")
                asset.write_bytes(b"// second revision\n"*128)
                after=client.get("/assets/sample.js",headers={"Accept-Encoding":"gzip","If-None-Match":before.headers["etag"]})
                self.assertEqual(after.status_code,200)
                self.assertNotEqual(after.headers["etag"],before.headers["etag"])
                self.assertEqual(after.content,asset.read_bytes())
