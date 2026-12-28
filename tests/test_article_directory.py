import unittest
from fastapi.testclient import TestClient
from app.web import app
from app.modules.interviews.guest_content import ARTICLES

class ArticleDirectoryTests(unittest.TestCase):
    def test_real_catalogue_and_links(self):
        with TestClient(app) as c:
            r=c.get("/articles")
            self.assertEqual(r.status_code,200)
            self.assertIn('id="articles-directory"',r.text)
            self.assertEqual(r.text.count('data-article-slug='),len(ARTICLES))
            for slug in ARTICLES:
                self.assertIn(f'href="/articles/{slug}"',r.text)
                self.assertIn(f'href="/guest/setup?article={slug}"',r.text)
            self.assertIn("Interview Preparation Articles",r.text)
            self.assertNotIn("Field Guides",r.text)
            self.assertNotIn("Editorial Playbooks",r.text)
            self.assertNotIn("Most Read",r.text)
            self.assertNotIn("Gaze Stability",r.text)
            self.assertNotIn("cdn.tailwindcss.com",r.text)
