import unittest
from fastapi.testclient import TestClient
from app.web import app
from html.parser import HTMLParser

class PublicNavbarTests(unittest.TestCase):
    def test_public_practice_button_is_not_guest_only(self):
        with TestClient(app) as c:
            for path in ("/","/features","/role-tracks","/feedback","/articles","/articles/star"):
                r=c.get(path);self.assertEqual(r.status_code,200)
                self.assertIn("data-public-practice>",r.text)
                self.assertIn("Start Free Session",r.text)
                self.assertIn('data-account-state="guest"',r.text)
                self.assertNotIn("data-ic-session-link hidden",r.text)
                self.assertRegex(r.text,r"stitch-navbar-popover\.css\?v=[A-Za-z0-9_-]+")
            css=c.get("/v2-static/stitch-navbar-popover.css")
            self.assertEqual(css.status_code,200)
            self.assertIn(".ic-account-menu",css.text)
