from html import unescape
import unittest

from fastapi.testclient import TestClient

from app.modules.interviews.guest_content import ARTICLES
from app.web import app


class LearningHubTests(unittest.TestCase):
    def test_short_articles_publish_matching_practice_links(self):
        with TestClient(app) as client:
            index = client.get("/articles")
            self.assertEqual(index.status_code, 200)
            for slug, article in ARTICLES.items():
                path = "/articles/" + slug
                self.assertIn(path, index.text)
                page = client.get(path)
                self.assertEqual(page.status_code, 200)
                self.assertIn(article[0], unescape(page.text))
                self.assertIn('href="/guest/setup?article=' + slug + '"', page.text)
                self.assertIn("Weak Answer", page.text)
                self.assertIn("Strong Answer", page.text)
                self.assertIn(article[3], unescape(page.text))
                self.assertIn(article[4], unescape(page.text))

    def test_preserved_historical_question_inventory(self):
        from app.modules.learning.lessons import LESSONS
        from app.modules.learning.practice import PRACTICE
        self.assertEqual(set(LESSONS), set(PRACTICE))
        self.assertEqual(len(LESSONS), 24)
        prompts = set()
        for questions in PRACTICE.values():
            self.assertEqual(len(questions), 3)
            for question, outline in questions:
                self.assertTrue(question.strip())
                self.assertTrue(outline.strip())
                self.assertNotIn(question, prompts)
                prompts.add(question)

    def test_catalog_api_remains_read_only(self):
        with TestClient(app) as client:
            response = client.get("/api/v1/learning-hub/categories")
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(data["status"], "planned_directory")
            self.assertEqual(len({c["slug"] for c in data["categories"]}), 10)
            self.assertEqual(client.post("/api/v1/learning-hub/categories", json={}).status_code, 405)

    def test_legacy_catalog_entry_points_redirect(self):
        with TestClient(app) as client:
            for path in ("/learning", "/learning-hub", "/learning-hub/old-category",
                         "/learning-introduction", "/learning-hub/software-engineering/encapsulation", "/saved-topics"):
                response = client.get(path, follow_redirects=False)
                self.assertEqual(response.status_code, 308, path)
                self.assertEqual(response.headers["location"], "/articles", path)
