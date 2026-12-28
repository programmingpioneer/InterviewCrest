"""Private on-demand navbar summary; never expose another candidate's data."""
import unittest
from tests import test_guest_archive as archive_fixture
from tests import test_account_workspace as account_fixture

class NavbarPopoverTests(unittest.TestCase):
    setUp=archive_fixture.ArchiveTest.setUp

    def test_summary_uses_owned_history_and_comparable_growth(self):
        endpoint="/api/v1/auth/navbar-summary"
        self.assertEqual(self.client.get(endpoint).status_code,401)
        self.client.cookies.set("ic_session",self.token)
        r=self.client.get(endpoint)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(r.json(),{"latest":100,"growth":100,"runs":4,"handle":None})
        self.assertNotIn("A 503",r.text)
        self.assertNotIn("archive@example.com",r.text)
        self.assertNotIn(f"{5:032x}",r.text)

class EmptyNavbarPopoverTests(unittest.TestCase):
    setUp=account_fixture.AccountWorkspaceTests.setUp
    sign_in=account_fixture.AccountWorkspaceTests.sign_in

    def test_empty_and_handle_are_owner_only(self):
        endpoint="/api/v1/auth/navbar-summary"
        self.sign_in()
        self.assertEqual(self.client.get(endpoint).json(),{"latest":None,"growth":None,"runs":0,"handle":None})
        h={"Origin":"https://testserver"}
        self.assertEqual(self.client.post("/api/v1/auth/workspace-profile",json={"name":"Test Owner","handle":"owner.qa"},headers=h).status_code,200)
        self.assertEqual(self.client.get(endpoint).json()["handle"],"owner.qa")
        self.sign_in(self.other_token)
        self.assertEqual(self.client.get(endpoint).json(),{"latest":None,"growth":None,"runs":0,"handle":None})
