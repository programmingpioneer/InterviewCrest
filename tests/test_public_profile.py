import unittest
from tests.test_guest_archive import ArchiveTest
from app.db.models import User
from sqlalchemy import select

class PublicProfileTests(ArchiveTest):
    def test_private_opt_in_and_selected_results(self):
        self.client.cookies.set("ic_session",self.token)
        profile="/api/v1/auth/workspace-profile"
        h={"Origin":"https://testserver"}
        self.assertEqual(self.client.post(profile,json={"name":"Archive QA","handle":"archive.qa","headline":"Backend practice"},headers=h).status_code,200)
        self.assertEqual(self.client.get("/u/archive.qa").status_code,404)
        self.assertEqual(self.client.get("/profile/public-preview").status_code,200)
        endpoint="/api/v1/auth/workspace-sharing"
        self.assertEqual(self.client.post(endpoint,json={"enabled":True,"session_ids":[f"{5:032x}"]},headers=h).status_code,422)
        self.assertEqual(self.client.post(endpoint,json={"enabled":True,"session_ids":[f"{1:032x}",f"{2:032x}"]},headers=h).status_code,200)
        self.client.cookies.clear()
        r=self.client.get("/u/archive.qa");self.assertEqual(r.status_code,200)
        self.assertIn("Archive QA",r.text)
        self.assertIn("Backend Developer",r.text)
        self.assertNotIn("Data Analyst",r.text.split('<div id="public-profile">',1)[1].split("</main>",1)[0])
        self.assertEqual(r.text.count("data-shared-navbar"),1)
        self.assertNotIn("archive@example.com",r.text)
        self.assertNotIn("A 503 indicates a server error.",r.text)
        self.assertNotIn(f"{1:032x}",r.text)
        self.assertNotIn("/guest/report/",r.text)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertIn("noindex",r.headers["x-robots-tag"])
        self.assertEqual(self.client.get("/profile/public-preview",follow_redirects=False).status_code,303)
        self.client.cookies.set("ic_session",self.token)
        self.assertEqual(self.client.post(endpoint,json={"enabled":False,"session_ids":[]},headers=h).status_code,200)
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/u/archive.qa").status_code,404)
        self.assertEqual(self.client.get("/u/archive.qa/image/avatar").status_code,404)
    def test_media_and_handle_revocation(self):
        import io
        from PIL import Image
        self.client.cookies.set("ic_session",self.token)
        h={"Origin":"https://testserver"}
        profile="/api/v1/auth/workspace-profile";endpoint="/api/v1/auth/workspace-sharing"
        self.assertEqual(self.client.post(profile,json={"name":"Archive QA","handle":"archive.qa"},headers=h).status_code,200)
        image=io.BytesIO();Image.new("RGB",(32,32),"blue").save(image,format="PNG")
        self.assertEqual(self.client.post("/api/v1/auth/workspace-image/avatar",content=image.getvalue(),headers={**h,"Content-Type":"image/png"}).status_code,200)
        self.assertEqual(self.client.post(endpoint,json={"enabled":True,"session_ids":[]},headers={"Origin":"https://other.example"}).status_code,403)
        self.assertEqual(self.client.get("/u/archive.qa/image/avatar").status_code,404)
        self.assertEqual(self.client.post(endpoint,json={"enabled":True,"session_ids":[]},headers=h).status_code,200)
        self.assertEqual(self.client.post(profile,json={"name":"Archive QA","handle":"changed.qa"},headers=h).status_code,409)
        self.client.cookies.clear()
        r=self.client.get("/u/archive.qa/image/avatar")
        self.assertEqual(r.status_code,404)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(self.client.get(endpoint).status_code,401)
        r=self.client.get("/u/archive.qa");self.assertIn("0 sessions",r.text);self.assertNotIn("Backend Developer",r.text)
        self.client.cookies.set("ic_session",self.token)
        self.assertEqual(self.client.post(endpoint,json={"enabled":False,"session_ids":[]},headers=h).status_code,200)
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/u/archive.qa/image/avatar").status_code,404)

    def test_public_profile_excludes_private_profile_fields_and_media(self):
        from app.db.models import CandidateWorkspaceProfile, User
        self.client.cookies.set("ic_session",self.token)
        h={"Origin":"https://testserver"}
        self.assertEqual(self.client.post("/api/v1/auth/workspace-profile",json={"name":"Archive QA","handle":"archive.qa"},headers=h).status_code,200)
        with self.app.state.session_factory.begin() as db:
            user=db.scalar(select(User).where(User.email=="archive@example.com"))
            profile=db.get(CandidateWorkspaceProfile,user.id)
            profile.bio="PRIVATE_BIO_UNIQUE"
            profile.headline="PRIVATE_HEADLINE_UNIQUE"
            profile.location="PRIVATE_LOCATION_UNIQUE"
            profile.prep_focus="PRIVATE_FOCUS_UNIQUE"
            profile.domains="PRIVATE_DOMAINS_UNIQUE"
            profile.linkedin="https://example.com/PRIVATE_SOCIAL_UNIQUE"
        self.assertEqual(self.client.post("/api/v1/auth/workspace-sharing",json={"enabled":True,"session_ids":[f"{1:032x}"]},headers=h).status_code,200)
        preview=self.client.get("/profile/public-preview")
        self.client.cookies.clear()
        public=self.client.get("/u/archive.qa")
        for r in (preview,public):
            self.assertEqual(r.status_code,200)
            self.assertIn("Archive QA",r.text)
            self.assertIn("@archive.qa",r.text)
            self.assertIn("Backend Developer",r.text)
            self.assertNotIn("PRIVATE_",r.text)
            self.assertNotIn("workspace-image/",r.text)
            self.assertNotIn("/image/avatar",r.text)
            self.assertNotIn("/image/cover",r.text)
            self.assertNotIn("Speaking Pace",r.text)
            self.assertNotIn("Camera lighting",r.text)
        self.assertEqual(self.client.get("/u/archive.qa/image/avatar").status_code,404)
        self.assertEqual(self.client.get("/u/archive.qa/image/cover").status_code,404)

    def test_publish_without_handle_or_links(self):
        self.client.cookies.set("ic_session",self.token)
        h={"Origin":"https://testserver"}
        endpoint="/api/v1/auth/workspace-sharing"
        response=self.client.post(endpoint,json={"enabled":True,"session_ids":[]},headers=h)
        self.assertEqual(response.status_code,200)
        handle=response.json()["handle"]
        self.assertRegex(handle,r"^[a-z0-9][a-z0-9._-]{1,30}[a-z0-9]$")
        self.assertTrue(response.json()["enabled"])
        self.client.cookies.clear()
        public=self.client.get("/u/"+handle)
        self.assertEqual(public.status_code,200)
        self.assertIn("0 sessions",public.text)
        self.assertNotIn("archive@example.com",public.text)
        self.client.cookies.set("ic_session",self.token)
        self.assertEqual(self.client.post(endpoint,json={"enabled":False,"session_ids":[]},headers=h).status_code,200)
        self.assertEqual(self.client.get("/u/"+handle).status_code,404)
        again=self.client.post(endpoint,json={"enabled":True,"session_ids":[]},headers=h)
        self.assertEqual(again.json()["handle"],handle)

    def test_owner_profile_displays_private_details_only_to_owner(self):
        self.client.cookies.set("ic_session",self.token)
        h={"Origin":"https://testserver"}
        profile="/api/v1/auth/workspace-profile"
        response=self.client.post(profile,json={"name":"Archive QA","handle":"archive.qa","bio":"OWNER_ONLY_PRIVATE_BIO","location":"OWNER_ONLY_LOCATION","linkedin":"https://www.linkedin.com/in/OWNER_ONLY_LINK","prep_focus":"OWNER_ONLY_GOAL"},headers=h)
        self.assertEqual(response.status_code,200)
        owner=self.client.get("/profile/me")
        self.assertEqual(owner.status_code,200)
        self.assertIn("OWNER_ONLY_PRIVATE_BIO",owner.text)
        self.assertIn("OWNER_ONLY_LOCATION",owner.text)
        self.assertIn("OWNER_ONLY_LINK",owner.text)
        self.assertIn("OWNER_ONLY_GOAL",owner.text)
        self.assertNotRegex(owner.text,r"\{\{[A-Z_0-9]+\}\}")
        self.assertNotIn("Amina Tariq",owner.text)
        self.assertIn("Currently Preparing For",owner.text)
        self.assertIn("Reference Score Progression",owner.text)
        self.assertEqual(owner.text.count('class="public-highlight '),3)
        self.assertIn("Score Bars",owner.text)
        self.assertIn("Change from Baseline",owner.text)
        self.assertEqual(owner.text.count('role="tabpanel"'),3)
        self.assertEqual(owner.headers["cache-control"],"no-store")
        preview=self.client.get("/profile/public-preview")
        self.assertNotIn("OWNER_ONLY_",preview.text)
        self.assertNotRegex(preview.text,r"\{\{[A-Z_0-9]+\}\}")
        self.assertNotIn("Amina Tariq",preview.text)
        self.client.post("/api/v1/auth/workspace-sharing",json={"enabled":True,"session_ids":[]},headers=h)
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/profile/me",follow_redirects=False).status_code,303)
        self.assertNotIn("OWNER_ONLY_",self.client.get("/u/archive.qa").text)
