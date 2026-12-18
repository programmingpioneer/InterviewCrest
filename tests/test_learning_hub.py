import unittest
from fastapi.testclient import TestClient
from app.web import app
from app.modules.learning.catalog import CATEGORIES

class LearningHubTests(unittest.TestCase):
    def test_catalog_read_only(self):
        with TestClient(app) as client:
            response=client.get("/api/v1/learning-hub/categories")
            self.assertEqual(response.status_code,200)
            data=response.json()
            self.assertEqual(data["status"],"planned_directory")
            self.assertEqual(len(data["categories"]),10)
            self.assertEqual(len({c["slug"] for c in data["categories"]}),10)
            self.assertEqual(client.post("/api/v1/learning-hub/categories",json={}).status_code,405)
    def test_pages_and_unknown_slug(self):
        with TestClient(app) as client:
            response=client.get("/learning-hub")
            self.assertEqual(response.status_code,200)
            self.assertIn("no reviewed questions published yet",response.text)
            for c in CATEGORIES:
                self.assertIn("/learning-hub/"+c.slug,response.text)
                detail=client.get("/learning-hub/"+c.slug)
                self.assertEqual(detail.status_code,200)
                self.assertIn("not published lessons or verified interview questions",detail.text)
            self.assertEqual(client.get("/learning-hub/not-a-category").status_code,404)
    def test_existing_guide_anchors(self):
        with TestClient(app) as client:
            response=client.get("/learning")
            self.assertEqual(response.status_code,200)
            for anchor in ("star-method","problem-solving","first-interview","architecture-tradeoffs","leadership-ownership","interviewer-questions"):
                self.assertIn('id="'+anchor+'"',response.text)

if __name__=="__main__":unittest.main()
