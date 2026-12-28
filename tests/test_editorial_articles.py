import unittest
from html import unescape
from fastapi.testclient import TestClient
from app.web import app
from app.modules.interviews.editorial import EDITORIAL
from app.modules.interviews.guest_content import ARTICLES,article_meta
from app.modules.interviews.article_interview import article_questions
from app.seo import public_paths

class EditorialArticlesTests(unittest.TestCase):
    def test_researched_long_form_and_new_routes(self):
        self.assertEqual(len(EDITORIAL),12)
        self.assertEqual(set(EDITORIAL),set(ARTICLES))
        with TestClient(app) as client:
            directory=client.get("/articles")
            self.assertEqual(directory.status_code,200)
            self.assertIn("12 Articles",directory.text)
            for slug,guide in EDITORIAL.items():
                body=" ".join([guide["lead"],guide["before"],guide["after"],guide["analysis"],*guide["drill"],*(p for _,paragraphs in guide["sections"] for p in paragraphs)])
                self.assertGreaterEqual(len(body.split()),350,slug)
                self.assertGreaterEqual(article_meta(slug)["minutes"],3,slug)
                self.assertEqual(len(guide["sections"]),3)
                self.assertGreaterEqual(len(guide["sources"]),2)
                self.assertEqual(len(article_questions(slug,False)),3)
                self.assertEqual(len(article_questions(slug,True)),14)
                self.assertIn("/articles/"+slug,public_paths())
                r=client.get("/articles/"+slug)
                self.assertEqual(r.status_code,200,slug)
                self.assertIn('id="sources"',r.text)
                self.assertIn('href="/guest/setup?article='+slug+'&amp;duration=300"',r.text)
                for heading,paragraphs in guide["sections"]:
                    self.assertIn(heading,unescape(r.text),slug)
                    for paragraph in paragraphs:self.assertIn(paragraph,unescape(r.text),slug)
                for name,url in guide["sources"]:
                    self.assertTrue(url.startswith("https://"))
                    self.assertIn(url,r.text)
                self.assertNotIn("{{EDITORIAL_SECTIONS}}",r.text)
            home=client.get("/")
            self.assertIn("Tell me about yourself:",unescape(home.text))
            self.assertNotIn("{{ARTICLE_",home.text)
