import unittest
from tests import test_staging_workspace_media as fixture
class CandidateAssetCacheTest(unittest.TestCase):
    setUp=fixture.WorkspaceMediaTests.setUp
    def test_static_freshness_and_private_boundary(self):
        original_bytes=conditional_bytes=0
        for asset in ("guest.js","stitch-navbar-popover.css","ic-lucide-icons.svg","stitch-auth-material-symbols.woff2","profile-stitch-cover.webp"):
            path="/v2-static/"+asset
            fresh=self.client.get(path+"?v=cache-fixture")
            self.assertEqual(fresh.status_code,200)
            self.assertEqual(fresh.headers.get("cache-control"),"public, max-age=3600, must-revalidate")
            self.assertNotIn("immutable",fresh.headers["cache-control"])
            self.assertIn("etag",fresh.headers)
            unchanged=self.client.get(path+"?v=cache-fixture",headers={"If-None-Match":fresh.headers["etag"]})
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
