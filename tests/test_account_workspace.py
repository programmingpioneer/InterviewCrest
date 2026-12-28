"""Owner-scoped account APIs and signed-in practice data."""
import tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base,Category,User,utcnow
from app.modules.auth.security import hash_password
from app.modules.auth.service import issue_session

ORIGIN="https://testserver";HEADERS={"Origin":ORIGIN}
class AccountWorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        path=Path(temp.name)/"account.sqlite";engine=create_engine("sqlite:///"+path.as_posix())
        Base.metadata.create_all(engine);engine.dispose()
        self.app=create_connected_app(path,ORIGIN)
        self.addCleanup(self.app.state.engine.dispose)
        with self.app.state.session_factory.begin() as db:
            db.add_all([Category(id=1,slug="software-engineering",name="Software Engineer"),
                        Category(id=2,slug="data-analyst",name="Data Analyst"),
                        Category(id=3,slug="not-practice-role",name="Unsupported")])
            self.owner=User(name="Test Owner",email="owner@example.com",password_hash=hash_password("Owner-password-123"),verified_at=utcnow())
            self.other=User(name="Other Candidate",email="other@example.com",password_hash=hash_password("Other-password-123"),verified_at=utcnow())
            db.add_all([self.owner,self.other]);db.flush()
            self.token=issue_session(db,self.owner);self.second=issue_session(db,self.owner);self.other_token=issue_session(db,self.other)
        self.client=TestClient(self.app,base_url=ORIGIN);self.addCleanup(self.client.close)
    def sign_in(self,token=None):self.client.cookies.set("ic_session",token or self.token)
    def test_navbar_identity_only_for_verified_session(self):
        r=self.client.get("/api/v1/auth/navbar")
        self.assertEqual(r.json(),{"authenticated":False})
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.sign_in()
        self.assertEqual(self.client.get("/api/v1/auth/navbar").json(),{"authenticated":True,"name":"Test Owner","email":"owner@example.com"})
    def test_profile_save_is_owner_scoped_and_configure_defaults(self):
        endpoint="/api/v1/auth/profile"
        self.assertEqual(self.client.get(endpoint).status_code,401)
        self.assertEqual(self.client.post(endpoint,headers=HEADERS,json={"name":"Changed Name","target_role_id":2,"level":"entry"}).status_code,401)
        self.sign_in()
        self.assertEqual(self.client.post(endpoint,headers={"Origin":"https://foreign.example"},json={"name":"Changed Name","target_role_id":2,"level":"entry"}).status_code,403)
        self.assertEqual(self.client.post(endpoint,headers=HEADERS,json={"name":"Changed Name","target_role_id":3,"level":"entry"}).status_code,422)
        self.assertEqual(self.client.post(endpoint,headers=HEADERS,json={"name":"Changed Name","target_role_id":2,"level":"entry","user_id":self.other.id}).status_code,422)
        r=self.client.post(endpoint,headers=HEADERS,json={"name":"Updated Owner","target_role_id":2,"level":"entry"})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get(endpoint).json()["target_role_id"],2)
        self.assertEqual(self.client.get(endpoint).json()["name"],"Updated Owner")
        self.assertIn('value="2" selected',self.client.get("/guest/setup").text)
        self.assertIn('value="entry" checked',self.client.get("/guest/setup").text)
        self.assertIn('value="1" selected',self.client.get("/guest/setup?role=1&level=mid").text)
        self.assertIn('value="mid" checked',self.client.get("/guest/setup?role=1&level=mid").text)
        self.sign_in(self.other_token)
        self.assertEqual(self.client.get(endpoint).json()["name"],"Other Candidate")
        self.assertIsNone(self.client.get(endpoint).json()["target_role_id"])
    def test_change_password_requires_current_and_revokes_existing_sessions(self):
        self.sign_in()
        api="/api/v1/auth/change-password"
        bad=self.client.post(api,headers=HEADERS,json={"current_password":"Wrong-password-123","new_password":"Fresh-password-123"})
        self.assertEqual(bad.status_code,400)
        self.assertNotIn("Wrong-password-123",bad.text)
        good=self.client.post(api,headers=HEADERS,json={"current_password":"Owner-password-123","new_password":"Fresh-password-123"})
        self.assertEqual(good.status_code,200,good.text)
        self.assertEqual(self.client.get("/api/v1/auth/session-status").json(),{"authenticated":False})
        self.sign_in(self.second)
        self.assertEqual(self.client.get("/api/v1/auth/session-status").json(),{"authenticated":False})
        self.assertEqual(self.client.post("/api/v1/auth/login",headers=HEADERS,json={"email":"owner@example.com","password":"Fresh-password-123"}).status_code,200)
    def test_pages_have_connected_account_controls(self):
        self.sign_in()
        for path,marker in [("/profile",'id="account-profile-form"'),("/settings",'id="account-password-form"'),("/guest/history",'id="account-history-search"'),("/my-progress",'id="account-trend"')]:
            r=self.client.get(path); self.assertEqual(r.status_code,200)
            self.assertIn(marker,r.text)
            self.assertEqual(r.headers["cache-control"],"no-store")
            self.assertIn("noindex",r.headers["x-robots-tag"])

    def test_workspace_profile_private_fields_and_duration(self):
        endpoint="/api/v1/auth/workspace-profile"
        self.assertEqual(self.client.get(endpoint).status_code,401)
        self.sign_in()
        payload={"name":"Updated Owner","target_role_id":2,"level":"entry","handle":"Owner.QA","headline":"Frontend Engineer","location":"Peshawar","bio":"Learning engineering","linkedin":"https://www.linkedin.com/in/owner","github":"https://github.com/owner","portfolio":"https://owner.example.com","twitter":"@owner_qa","domains":"Python","weekly_goal":3,"prep_focus":"SQL","duration":300}
        r=self.client.post(endpoint,json=payload,headers=HEADERS)
        self.assertEqual(r.status_code,200,r.text)
        data=r.json()
        self.assertEqual(data["handle"],"owner.qa")
        self.assertFalse(data["public_enabled"])
        self.assertEqual(data["headline"],"Frontend Engineer")
        self.assertEqual(self.client.get(endpoint).json()["duration"],300)
        self.assertIn('value="300" checked',self.client.get("/guest/setup").text)
        self.assertIn('value="60" checked',self.client.get("/guest/setup?duration=60").text)
        self.assertEqual(self.client.post(endpoint,json={**payload,"portfolio":"javascript:alert(1)"},headers=HEADERS).status_code,422)
        self.assertEqual(self.client.post(endpoint,json={**payload,"public_enabled":True},headers=HEADERS).status_code,422)
        self.assertEqual(self.client.post(endpoint,json=payload,headers={"Origin":"https://evil.example"}).status_code,403)
        self.sign_in(self.other_token)
        self.assertEqual(self.client.get(endpoint).json()["handle"],"")
        self.assertEqual(self.client.post(endpoint,json=payload,headers=HEADERS).status_code,409)
        self.assertEqual(self.client.get("/u/owner.qa").status_code,404)

    def test_workspace_images_private_and_reencoded(self):
        import io
        from PIL import Image
        self.sign_in()
        path="/api/v1/auth/workspace-image/avatar"
        buf=io.BytesIO();Image.new("RGB",(32,32),"blue").save(buf,format="PNG")
        response=self.client.post(path,content=buf.getvalue(),headers={**HEADERS,"Content-Type":"image/png"})
        self.assertEqual(response.status_code,200,response.text)
        media=self.client.get(path)
        self.assertEqual(media.headers["content-type"],"image/webp")
        self.assertEqual(media.headers["cache-control"],"no-store")
        self.assertTrue(media.content.startswith(b"RIFF"))
        self.assertTrue(self.client.get("/api/v1/auth/navbar").json()["has_avatar"])
        self.assertEqual(self.client.post(path,content=b"<svg/>",headers={**HEADERS,"Content-Type":"image/svg+xml"}).status_code,422)
        self.assertEqual(self.client.post(path,content=b"x"*(4*1024*1024+1),headers={**HEADERS,"Content-Type":"image/png"}).status_code,413)
        self.sign_in(self.other_token)
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertNotIn("has_avatar",self.client.get("/api/v1/auth/navbar").json())
        self.sign_in();self.assertEqual(self.client.delete(path,headers=HEADERS).status_code,200)
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertNotIn("has_avatar",self.client.get("/api/v1/auth/navbar").json())

    def test_workspace_session_revocation_scoped(self):
        self.sign_in()
        endpoint="/api/v1/auth/workspace-sessions"
        r=self.client.get(endpoint);self.assertEqual(r.status_code,200)
        sessions=r.json()["sessions"]
        self.assertEqual(len(sessions),2)
        self.assertEqual(sum(s["current"] for s in sessions),1)
        current=next(s for s in sessions if s["current"]);other=next(s for s in sessions if not s["current"])
        self.assertNotIn("token_digest",r.text)
        self.assertEqual(self.client.post(endpoint+"/revoke",json={"session_id":current["id"]},headers=HEADERS).status_code,422)
        self.assertEqual(self.client.post(endpoint+"/revoke",json={"session_id":other["id"]},headers=HEADERS).status_code,200)
        self.sign_in(self.second)
        self.assertEqual(self.client.get(endpoint).status_code,401)
        self.sign_in(self.other_token)
        self.assertEqual(len(self.client.get(endpoint).json()["sessions"]),1)

    def test_workspace_stitch_form_sections(self):
        self.sign_in()
        for path in ("/profile","/settings"):
            html=self.client.get(path).text
            for marker in ('id="profile-workspace"','id="account-profile-form"','id="account-password-form"','id="pf-headline"','id="profile-image-avatar"','id="workspace-sessions"'):
                self.assertIn(marker,html)
            self.assertIn('data-mode-duration="900" aria-pressed="true"',html)
            self.assertNotIn("{{MODE_",html)
            self.assertNotIn("Amina Tariq",html)
            self.assertNotIn("91% gaze lock",html)
