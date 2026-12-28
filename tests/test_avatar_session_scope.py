from tests import test_account_workspace as fixture
from io import BytesIO
from PIL import Image
import unittest
from urllib.parse import urlsplit,parse_qs

class AvatarSessionScopeTest(unittest.TestCase):
    setUp=fixture.AccountWorkspaceTests.setUp
    sign_in=fixture.AccountWorkspaceTests.sign_in
    def test_private_avatar_bound_to_same_authenticated_session(self):
        def upload(color):
            img=BytesIO();Image.new("RGB",(30,30),color).save(img,"PNG")
            self.assertEqual(self.client.post("/api/v1/auth/workspace-image/avatar",content=img.getvalue(),headers={"Origin":"https://testserver","Content-Type":"image/png"}).status_code,200)
        self.sign_in();upload("red")
        first=self.client.get("/api/v1/auth/navbar").json()
        self.assertTrue(first["has_avatar"])
        url=first["avatar_url"]
        self.assertRegex(url,r"^/api/v1/auth/workspace-image/avatar\?scope=[0-9a-f]{32}$")
        self.assertNotIn(self.token,url)
        photo=self.client.get(url)
        self.assertEqual(photo.status_code,200)
        self.assertEqual(photo.headers["cache-control"],"no-store")
        self.assertIn(url.replace("&","&amp;"),self.client.get("/profile/me").text)
        self.assertIn(url.replace("&","&amp;"),self.client.get("/settings").text)
        self.sign_in(self.other_token);upload("blue")
        other=self.client.get("/api/v1/auth/navbar").json()
        self.assertNotEqual(url,other["avatar_url"])
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.client.get(other["avatar_url"]).status_code,200)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(url).status_code,401)
        self.assertNotIn("avatar_url",self.client.get("/api/v1/auth/navbar").json())
