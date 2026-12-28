import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from app.web import app
from app.connected_web import create_connected_app
from app.db.models import Base
from app.core.config import Settings
from app.db.session import build_engine
from app.public_pages import PAGES

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.hrefs=[];self.headings=0;self.ids=set()
    def handle_starttag(self,tag,attrs):
        if tag=="a":self.hrefs.append(dict(attrs).get("href",""))
        if tag=="h1":self.headings+=1
        if "id" in dict(attrs):self.ids.add(dict(attrs)["id"])

class PublicPagesTests(unittest.TestCase):
    def check_pages(self,client,connected=False):
        targets=set()
        for path in PAGES:
            r=client.get(path)
            self.assertEqual(r.status_code,200,path)
            self.assertIn('data-stitch-exact="home"',r.text,path)
            self.assertEqual(r.text.count("data-shared-navbar"),1,path)
            self.assertIn('data-public-practice>',r.text,path)
            self.assertRegex(r.text,r'<a href="/" class="[^"]*font-body text-label-sm[^"]*"[^>]*>Home</a>')
            self.assertNotIn("{{CONTENT}}",r.text)
            self.assertNotIn("{{NAV}}",r.text)
            self.assertIn("/v2-static/stitch-home-exact-tailwind.css",r.text,path)
            links=Links();links.feed(r.text)
            self.assertEqual(links.headings,1,path)
            for href in links.hrefs:
                target=urlsplit(href)
                # Only the owner-approved official device permissions guide is external.
                if path == "/interview/permissions" and href == "https://support.google.com/chrome/answer/2693767?co=GENIE.Platform%3DAndroid":
                    self.assertIn(f'href="{href}" target="_blank" rel="noopener noreferrer"', r.text)
                    continue
                self.assertFalse(target.scheme or target.netloc,href)
                self.assertTrue(href.startswith(("/", "#")) and not href.startswith("//"),href)
                if target.fragment:
                    self.assertIn(target.path or path,PAGES,href)
                    if target.path and target.path!=path:
                        other=Links();other.feed(client.get(target.path).text)
                        self.assertIn(target.fragment,other.ids,href)
                    else:
                        self.assertIn(target.fragment,links.ids,href)
                if target.path:
                    targets.add(href.split("#",1)[0])
            if path == "/":
                self.assertIn("/articles",links.hrefs)
                self.assertIn("/guest/setup",links.hrefs)
            self.assertFalse(any(urlsplit(h).path.startswith(("/learning-hub", "/learning-introduction", "/pricing")) for h in links.hrefs),path)
        for path in targets:
            r=client.get(path,follow_redirects=False)
            self.assertIn(r.status_code,(200,303),path)
            if r.status_code==303:
                expected = ("/login?view=guest-history" if connected and path == "/guest/history" else
                            "/login?view=history" if connected and path == "/interview/history" else
                            "/login?view=profile" if connected and path == "/profile" else "/login")
                self.assertEqual(r.headers["location"], expected, path)
        self.assertEqual(client.get("/v2-static/public-v3.css").status_code,200)
        self.assertEqual(client.get("/v2-static/public-nav.js").status_code,200)
        self.assertNotIn("/text-interview",targets)
        self.assertEqual(client.get("/text-interview").status_code,404)
        old=client.get("/live-interview",follow_redirects=False)
        self.assertEqual(old.status_code,308)
        self.assertEqual(old.headers["location"],"/guest/setup")
        self.assertNotIn("/live-interview",targets)
        self.assertNotIn("/live-interview",PAGES)
    def test_retired_public_tracks_and_guides(self):
        from app.modules.learning.lessons import LESSONS
        with TestClient(app) as client:
            for key in LESSONS:
                path = f"/v2-static/public-guides/{key}.html"
                response = client.get(path, follow_redirects=False)
                self.assertEqual(response.status_code, 308, path)
                self.assertEqual(response.headers["location"], "/articles", path)
                track = "/v2-static/public-tracks/" + key.split("/", 1)[0] + ".html"
                self.assertEqual(client.get(track, follow_redirects=False).headers["location"], "/articles")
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
