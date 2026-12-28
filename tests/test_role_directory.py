import unittest
from fastapi.testclient import TestClient
from app.web import app
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES,fallback_questions
from tests import test_account_workspace as fixture

class RoleDirectoryTests(unittest.TestCase):
    def test_static_catalog_uses_real_prompts(self):
        with TestClient(app) as c:
            r=c.get("/role-tracks");self.assertEqual(r.status_code,200)
            self.assertIn('id="role-tracks-page"',r.text)
            self.assertEqual(r.text.count('data-role-slug="'),len(GUEST_ROLE_NAMES))
            for slug in GUEST_ROLE_NAMES:
                self.assertIn(f'/guest/setup?role={slug}&amp;level=mid',r.text)
                self.assertIn(fallback_questions(slug,"balanced","")[0]["text"].split("?")[0],r.text)
            self.assertNotIn("Staff Machine Learning Engineer",r.text)
            self.assertNotIn("Camera Active",r.text)
            self.assertIn('id="role-track-search"',r.text)
            self.assertIn('href="/role-tracks"',c.get("/").text)

class ConnectedRoleDirectoryTests(unittest.TestCase):
    setUp=fixture.AccountWorkspaceTests.setUp
    def test_catalog_only_active_supported_roles_and_slug_setup(self):
        r=self.client.get("/role-tracks")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.text.count('data-role-slug="'),2)
        self.assertNotIn("Unsupported",r.text)
        self.assertIn('/guest/setup?role=data-analyst&amp;level=mid',r.text)
        setup=self.client.get("/guest/setup?role=data-analyst&level=senior")
        self.assertIn('value="2" selected',setup.text)
        self.assertIn('value="senior" checked',setup.text)
        self.assertIn("/role-tracks",self.client.get("/features").text)
