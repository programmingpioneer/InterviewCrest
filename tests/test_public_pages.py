import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser
from fastapi.testclient import TestClient
from app.web import app
from app.connected_web import create_connected_app
from app.db.models import Base
from app.core.config import Settings
from app.db.session import build_engine
from app.public_pages import PAGES

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.hrefs=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":self.hrefs.append(dict(attrs).get("href",""))

class PublicPagesTests(unittest.TestCase):
    def check_pages(self,client,connected=False):
        targets=set()
        for path in PAGES:
            r=client.get(path)
            self.assertEqual(r.status_code,200,path)
            self.assertIn('class="candidate-v2 public-v3"',r.text)
            self.assertEqual(r.text.count("<h1>"),1)
            self.assertNotIn("{{CONTENT}}",r.text)
            self.assertNotIn("{{NAV}}",r.text)
            links=Links();links.feed(r.text)
            self.assertTrue(all(h=="#main" or (h.startswith("/") and "#" not in h) for h in links.hrefs),path)
            targets.update(h for h in links.hrefs if h.startswith("/"))
        for path in targets:
            r=client.get(path,follow_redirects=False)
            self.assertIn(r.status_code,(200,303),path)
            if r.status_code==303:self.assertEqual(r.headers["location"],"/login")
        self.assertEqual(client.get("/v2-static/public-v3.css").status_code,200)
        self.assertEqual(client.get("/v2-static/public-nav.js").status_code,200)
        self.assertIn("planned, not live",client.get("/text-interview").text)
        self.assertIn("No real-time AI provider",client.get("/live-interview").text)
    def test_preview_routes(self):
        with TestClient(app) as c:self.check_pages(c)
    def test_connected_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.sqlite"
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
            Base.metadata.create_all(engine);engine.dispose()
            connected=create_connected_app(path,"https://testserver")
            try:
                with TestClient(connected,base_url="https://testserver") as c:self.check_pages(c,True)
            finally:connected.state.engine.dispose()
