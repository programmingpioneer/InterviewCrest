import unittest
from fastapi.testclient import TestClient
from html import unescape
from app.web import app
from app.modules.interviews.guest_content import ARTICLES,article_meta

class GuideReaderTests(unittest.TestCase):
    def test_real_reader_content_and_sections(self):
        with TestClient(app) as c:
            for slug,a in ARTICLES.items():
                r=c.get("/articles/"+slug);self.assertEqual(r.status_code,200)
                self.assertIn('id="guide-reader"',r.text)
                self.assertEqual(r.text.count('data-guide-slug='),len(ARTICLES))
                for value in (a[0],a[2],a[3],a[4],article_meta(slug)["prompt"]):
                    self.assertIn(value,unescape(r.text))
                for anchor in ("overview","framework","checklist","comparison","practice"):
                    self.assertIn('id="'+anchor+'"',r.text)
                    self.assertIn('href="#'+anchor+'"',r.text)
                self.assertIn('href="/guest/setup?article='+slug+'"',r.text)
                self.assertIn('href="/guest/setup?article='+slug+'&amp;duration=300"',r.text)
                self.assertNotIn("cdn.tailwindcss.com",r.text)
            self.assertEqual(c.get("/articles/not-found").status_code,404)
