import os,tempfile,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.connected_web import create_connected_app
from app.db.models import Base, User, Category, utcnow
from app.db.session import build_engine
from app.core.config import Settings
from app.modules.auth.security import hash_password
from app.seo import public_paths

class InterviewFlowsSEOTests(unittest.TestCase):
    def test_public_inventory_and_private_topic_role_reports(self):
        origin="https://testserver";headers={"Origin":origin}
        with tempfile.TemporaryDirectory() as folder:
            db_path=Path(folder)/"test.sqlite"
            engine=build_engine(Settings("test",origin,"","sqlite:///"+db_path.as_posix()))
            Base.metadata.create_all(engine);engine.dispose()
            app=create_connected_app(db_path,origin)
            try:
                with app.state.session_factory.begin() as db:
                    db.add_all([User(email="owner@example.com",name="Owner",password_hash=hash_password("Test-password-123"),verified_at=utcnow()),User(email="other@example.com",name="Other",password_hash=hash_password("Test-password-123"),verified_at=utcnow()),Category(id=1,name="Software Engineer",slug="software-engineering")])
                with TestClient(app,base_url=origin) as c:
                    with patch.dict(os.environ,{"IC_PUBLIC_SITE_URL":"https://interview.example"}):
                        hub=c.get("/articles")
                        self.assertEqual(hub.status_code,200)
                        self.assertIn('href="https://interview.example/articles"',hub.text)
                        self.assertIn('name="description"',hub.text)
                        self.assertIn("microphone=()",hub.headers["Permissions-Policy"])
                        self.assertIn("script-src 'self'",hub.headers["Content-Security-Policy"])
                        sitemap=c.get("/sitemap.xml")
                        self.assertEqual(sitemap.status_code,200)
                        for path in public_paths():self.assertIn("https://interview.example"+path+"</loc>",sitemap.text)
                        for private in ("/dashboard","/interview/results/","/api/","/login","/preview"):self.assertNotIn("https://interview.example"+private,sitemap.text)
                        self.assertIn("Sitemap: https://interview.example/sitemap.xml",c.get("/robots.txt").text)
                    with patch.dict(os.environ,{"IC_PUBLIC_SITE_URL":""}):
                        self.assertIn("Disallow: /",c.get("/robots.txt").text)
                        self.assertEqual(c.get("/sitemap.xml").status_code,503)
                    article=c.get("/articles/clear-wording")
                    self.assertEqual(article.status_code,200)
                    self.assertIn('name="description"',article.text)
                    self.assertIn("Practise this skill",article.text)
                    self.assertEqual(c.get("/learning-hub",follow_redirects=False).headers["location"],"/articles")
                    self.assertEqual(c.get("/interview/setup?topic=software-engineering/classes-and-objects",follow_redirects=False).headers["location"],"/articles")
                    self.assertEqual(c.get("/interview/setup",follow_redirects=False).headers["location"],"/guest/setup")
                    self.assertEqual(c.post("/api/v1/auth/login",headers=headers,json={"email":"owner@example.com","password":"Test-password-123"}).status_code,200)
                    setup=c.get("/guest/setup")
                    self.assertIn("noindex",setup.headers["X-Robots-Tag"])
                    self.assertEqual(setup.headers["Cache-Control"],"no-store")
                    self.assertIn("microphone=(self)",setup.headers["Permissions-Policy"])
                    self.assertIn("camera=(self)",setup.headers["Permissions-Policy"])
                    ids=[]
                    for mode in ("topic","role"):
                        payload={"category_id":1,"level":"entry","language":"en"}
                        if mode=="topic":payload["topic"]="software-engineering/classes-and-objects"
                        else:payload["practice"]="role"
                        create=c.post("/api/v1/interviews",headers={**headers,"Idempotency-Key":str(uuid4())},json=payload)
                        self.assertEqual(create.status_code,201,create.text)
                        sid=create.json()["id"];ids.append(sid)
                        self.assertEqual(c.post(f"/api/v1/interviews/{sid}/start",headers=headers).status_code,200)
                        for i in (0,2,4):
                            r=c.post(f"/api/v1/interviews/{sid}/answers",headers=headers,json={"sequence":i,"answer":"Owner-only synthetic response "+str(i)})
                            self.assertEqual(r.status_code,200,r.text)
                        report=c.get(f"/interview/results/{sid}")
                        self.assertEqual(report.status_code,200)
                        self.assertIn("Owner-only synthetic response",report.text)
                        self.assertIn("noindex",report.headers["X-Robots-Tag"])
                        self.assertEqual(report.headers["Cache-Control"],"no-store")
                        self.assertIn('data-topic="software-engineering/classes-and-objects"' if mode=="topic" else 'data-role-id="1"',report.text)
                    dashboard=c.get("/dashboard").text
                    self.assertNotIn("Topic-based interview",dashboard)
                    self.assertNotIn("Continue Learning",dashboard)
                    self.assertNotIn(f"/interview/results/{ids[0]}",dashboard)
                    history=c.get("/interview/history").text
                    self.assertNotIn(f"/interview/results/{ids[0]}",history)
                    self.assertIn(f"/interview/results/{ids[1]}",history)
                    topics=c.get("/interview/history?kind=topic").text
                    self.assertIn(f"/interview/results/{ids[0]}",topics)
                    self.assertNotIn(f"/interview/results/{ids[1]}",topics)
                    c.post("/api/v1/auth/logout",headers=headers)
                    for sid in ids:
                        r=c.get(f"/interview/results/{sid}",follow_redirects=False)
                        self.assertEqual(r.status_code,303)
                        self.assertEqual(r.headers["location"],f"/login?view=report&id={sid}")
                        self.assertIn("noindex",r.headers["X-Robots-Tag"])
                        self.assertIn(f'data-destination="/interview/results/{sid}"',c.get(r.headers["location"]).text)
                    self.assertIn('data-destination="/"',c.get("/login?view=report&id=https://evil.example").text)
                    self.assertEqual(c.post("/api/v1/auth/login",headers=headers,json={"email":"other@example.com","password":"Test-password-123"}).status_code,200)
                    for sid in ids:
                        denied=c.get(f"/interview/results/{sid}")
                        self.assertEqual(denied.status_code,404)
                        self.assertNotIn("Owner-only synthetic response",denied.text)
                        self.assertEqual(c.get(f"/api/v1/interviews/{sid}/turns").status_code,404)
            finally:app.state.engine.dispose()
