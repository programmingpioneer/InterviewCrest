"""Disposable integration security checks for guest and report boundaries.

No local preview data or external providers are used. All accounts and
transcripts are synthetic; a separate SQLite database is deleted after each test.
"""
from datetime import timedelta
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from app.connected_web import create_connected_app
from app.db.models import Base, Category, GuestInterview, InterviewSession, User, utcnow
from app.modules.auth.service import issue_session, revoke_session

ORIGIN = "https://testserver"
WRITE = {"Origin": ORIGIN}
API = "/api/v1/guest-interviews"


class GuestSecurityReadiness(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "security.sqlite"
        engine = create_engine("sqlite:///" + path.as_posix())
        Base.metadata.create_all(engine)
        engine.dispose()
        self.app = create_connected_app(path, ORIGIN)
        self.addCleanup(self.app.state.engine.dispose)
        self.app.state.guest_agents = None
        with self.app.state.session_factory.begin() as db:
            db.add(Category(id=1, slug="data-analyst", name="Data Analyst"))
        self.owner, self.outsider = self.client(), self.client()

    def client(self, token=None):
        c = TestClient(self.app, base_url=ORIGIN)
        self.addCleanup(c.close)
        if token:
            c.cookies.set("ic_session", token)
        return c

    def account(self, client, label):
        with self.app.state.session_factory.begin() as db:
            user = User(email=f"{label}@example.com", name=label,
                        password_hash="synthetic-unused", verified_at=utcnow())
            db.add(user)
            db.flush()
            token = issue_session(db, user)
        client.cookies.set("ic_session", token)
        return token

    def payload(self, identifier=None):
        return {"attempt":identifier or str(uuid4()),"role":1,"level":"entry",
                "focus":"balanced","live":False,"duration_seconds":60}

    def open(self, client=None):
        c = client or self.owner
        self.assertEqual(c.get("/guest/setup").status_code,200)
        response = c.post(API, headers=WRITE, json=self.payload())
        self.assertEqual(response.status_code,201,response.text)
        sid = response.json()["url"].rsplit("/",1)[-1]
        return sid, f"{API}/{sid}"

    def finish(self, client=None, text="I used a sample to check the counts."):
        c = client or self.owner
        sid, api = self.open(c)
        self.assertEqual(c.post(api+"/begin",headers=WRITE,json={}).status_code,200)
        for i in range(3):
            response = c.post(api+"/answer",headers=WRITE,json={"index":i,"text":text,"capture":"voice"})
            self.assertEqual(response.status_code,200,response.text)
        return sid, api

    def test_unclaimed_cross_session_access_and_mutation_denied(self):
        sid,api = self.open()
        self.outsider.get("/guest/setup")
        for path in (api, f"/guest/studio/{sid}", f"/guest/score/{sid}",f"/guest/report/{sid}"):
            self.assertEqual(self.outsider.get(path,follow_redirects=False).status_code,404,path)
        for suffix, data in (
            ("/begin",{}),("/turn-start",{"index":0}),("/answer",{"index":0,"text":"other","capture":"voice"}),
            ("/skip",{"index":0}),("/finish",{}),
        ):
            self.assertEqual(self.outsider.post(api+suffix,headers=WRITE,json=data).status_code,404,suffix)
        self.account(self.outsider,"outsider")
        self.assertEqual(self.outsider.post(api+"/claim",headers=WRITE,json={}).status_code,404)
        # Trying to create with an existing stolen session ID does not replace it.
        self.assertEqual(self.outsider.post(API,headers=WRITE,json=self.payload(sid)).status_code,404)
        self.assertEqual(self.owner.get(api).json()["answered"],0)

    def test_cancel_empty_session_does_not_save_report(self):
        sid,api=self.open()
        self.outsider.get("/guest/setup")
        self.assertEqual(self.outsider.post(api+"/finish",headers=WRITE,json={}).status_code,404)
        self.assertEqual(self.owner.post(api+"/finish",headers={"Origin":"https://untrusted.invalid"},json={}).status_code,403)
        self.assertEqual(self.owner.get(api).status_code,200)
        self.account(self.owner,"empty")
        result=self.owner.post(api+"/finish",headers=WRITE,json={})
        self.assertEqual(result.status_code,200,result.text)
        self.assertTrue(result.json()["cancelled"])
        self.assertTrue(result.json()["finished"])
        self.assertEqual(result.json()["url"],"/guest/setup")
        self.assertEqual(self.owner.post(api+"/finish",headers=WRITE,json={}).status_code,404)
        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).status_code,404)
        for path in (api,f"/guest/studio/{sid}",f"/guest/score/{sid}",f"/guest/report/{sid}"):
            self.assertEqual(self.owner.get(path,follow_redirects=False).status_code,404)
        with self.app.state.session_factory() as db:
            self.assertIsNone(db.get(GuestInterview,sid))
            self.assertEqual(db.scalar(select(func.count(InterviewSession.id))),0)

    def test_cancel_after_skips_discards_only_empty_session(self):
        from app.modules.interviews import guest
        for terminal in (False,True):
            sid,api=self.open()
            self.assertEqual(self.owner.post(api+"/begin",headers=WRITE,json={}).status_code,200)
            with self.app.state.session_factory() as db:
                item=db.get(GuestInterview,sid)
                state=guest.state_of(item)
                state["answer_wait_deadline"]=(utcnow()-timedelta(seconds=1)).isoformat()
                if terminal:
                    state["call_deadline"]=(utcnow()-timedelta(seconds=1)).isoformat()
                guest.save_state(db,item,state)
            result=self.owner.post(api+"/skip",headers=WRITE,json={"index":0})
            self.assertEqual(result.status_code,200,result.text)
            if not terminal:
                self.assertEqual(result.json()["spoken_count"],0)
                result=self.owner.post(api+"/finish",headers=WRITE,json={})
            self.assertTrue(result.json()["cancelled"])
            with self.app.state.session_factory() as db:
                self.assertIsNone(db.get(GuestInterview,sid))

    def test_partial_spoken_answer_still_preserves_feedback(self):
        sid,api=self.open()
        self.owner.post(api+"/begin",headers=WRITE,json={})
        self.assertEqual(self.owner.post(api+"/answer",headers=WRITE,json={"index":0,"text":"I do not know.","capture":"voice"}).status_code,200)
        result=self.owner.post(api+"/finish",headers=WRITE,json={})
        self.assertEqual(result.status_code,200)
        self.assertFalse(result.json().get("cancelled",False))
        self.assertEqual(result.json()["url"],f"/guest/score/{sid}")
        self.account(self.owner,"answered")
        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).status_code,200)
        self.assertEqual(self.owner.post(api+"/finish",headers=WRITE,json={}).status_code,200)
        with self.app.state.session_factory() as db:
            self.assertIsNotNone(db.get(GuestInterview,sid).claimed_session_id)

    def test_claim_requires_finished_guest_and_transfers_to_account(self):
        sid,api=self.open()
        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).status_code,401)
        self.account(self.owner,"owner")
        self.account(self.outsider,"outside")
        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).status_code,409)
        self.assertEqual(self.owner.post(api+"/begin",headers=WRITE,json={}).status_code,200)
        self.assertEqual(self.owner.post(api+"/answer",headers=WRITE,json={"index":0,"text":"I checked the records.","capture":"voice"}).status_code,200)
        self.assertEqual(self.owner.post(api+"/finish",headers=WRITE,json={}).status_code,200)
        target=self.owner.post(api+"/claim",headers=WRITE,json={})
        self.assertEqual(target.status_code,200)
        path=target.json()["url"]
        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).json()["url"],path)
        stale_guest=self.client()
        stale_guest.cookies.set("ic_guest",self.owner.cookies.get("ic_guest"))
        for c in (self.outsider,stale_guest):
            for p in (api,path,f"/guest/score/{sid}"):
                self.assertEqual(c.get(p,follow_redirects=False).status_code,404)
        self.assertEqual(self.outsider.post(api+"/claim",headers=WRITE,json={}).status_code,404)
        with self.app.state.session_factory() as db:
            self.assertEqual(db.scalar(select(func.count(InterviewSession.id))),1)

    def test_two_accounts_racing_claim_get_one_report_owner(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        sid,api=self.finish()
        self.account(self.owner,"racefirst")
        self.account(self.outsider,"racesecond")
        self.outsider.cookies.set("ic_guest",self.owner.cookies.get("ic_guest"))
        barrier=Barrier(2)
        def try_claim(client):
            barrier.wait(timeout=5)
            return client.post(api+"/claim",headers=WRITE,json={})
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures=[executor.submit(try_claim,c) for c in (self.owner,self.outsider)]
            results=[f.result(timeout=15) for f in futures]
        statuses=[r.status_code for r in results]
        self.assertEqual(statuses.count(200),1,statuses)
        self.assertIn(next(x for x in statuses if x!=200),(404,409))
        clients=(self.owner,self.outsider)
        winner=clients[statuses.index(200)]
        loser=clients[1-statuses.index(200)]
        self.assertEqual(winner.get(f"/guest/report/{sid}").status_code,200)
        self.assertEqual(loser.get(f"/guest/report/{sid}").status_code,404)
        with self.app.state.session_factory() as db:
            self.assertEqual(db.scalar(select(func.count(InterviewSession.id))),1)
            self.assertIsNotNone(db.get(GuestInterview,sid).claimed_session_id)

    def test_expired_guest_and_revoked_account_cookies_fail_closed(self):
        sid,api=self.finish()
        with self.app.state.session_factory.begin() as db:
            row=db.get(GuestInterview,sid)
            row.expires_at=utcnow()-timedelta(seconds=1)
        self.assertEqual(self.owner.get(api).status_code,404)
        self.account(self.owner,"expired")

        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).status_code,404)
        sid2,api2=self.finish()
        token=self.owner.cookies.get("ic_session")
        claim=self.owner.post(api2+"/claim",headers=WRITE,json={})
        self.assertEqual(claim.status_code,200)
        with self.app.state.session_factory.begin() as db:
            revoke_session(db,token)
        self.assertEqual(self.owner.get(claim.json()["url"],follow_redirects=False).status_code,404)
        self.assertEqual(self.owner.post(api2+"/claim",headers=WRITE,json={}).status_code,401)

    def test_origin_http_methods_and_request_size_fail_closed(self):
        sid,api=self.open()
        for headers in ({},{"Origin":"null"},{"Origin":"https://untrusted.invalid"},
                        {"Origin":"http://testserver"},{"Origin":"https://testserver.invalid"},
                        {"Origin":"https://testserver/path"},{"Origin":"https://testserver:443@untrusted.invalid"}):
            self.assertEqual(self.owner.post(api+"/begin",headers=headers,json={}).status_code,403,headers)
        # Safe methods cannot begin or finish.
        for path in (api+"/begin",api+"/finish",api+"/claim"):
            self.assertEqual(self.owner.get(path).status_code,405,path)
        self.assertEqual(self.owner.post(api+"/begin",headers=WRITE,json={}).status_code,200)
        huge={"index":0,"text":"A"*33000,"capture":"voice"}
        self.assertEqual(self.owner.post(api+"/answer",headers=WRITE,json=huge).status_code,413)
        over_answer={"index":0,"text":"A"*4001,"capture":"voice"}
        self.assertEqual(self.owner.post(api+"/answer",headers=WRITE,json=over_answer).status_code,422)
        invalid={"index":0,"text":"Test","capture":"voice","score":100}
        self.assertEqual(self.owner.post(api+"/answer",headers=WRITE,json=invalid).status_code,422)
        self.assertEqual(self.owner.get(api).json()["answered"],0)

    def test_guest_cookie_report_headers_and_html_escaping(self):
        setup = self.owner.get("/guest/setup")
        raw_cookie=setup.headers["set-cookie"].lower()
        for attribute in ("secure", "httponly","samesite=strict","max-age=86400","path=/"):
            self.assertIn(attribute,raw_cookie)
        text = '<script>synthetic_xss_marker()</script><img src=x onerror=synthetic_xss_marker()>'
        sid,api=self.finish(text=text)
        quick=self.owner.get(f"/guest/score/{sid}")
        self.assertNotIn("synthetic_xss_marker",quick.text)
        self.account(self.owner,"safecontent")
        claim=self.owner.post(api+"/claim",headers=WRITE,json={})
        report=self.owner.get(claim.json()["url"])
        self.assertEqual(report.status_code,200)
        self.assertIn("synthetic_xss_marker",report.text)
        self.assertNotIn("<script>synthetic_xss_marker()",report.text)
        self.assertNotIn("<img src=x onerror=synthetic_xss_marker()",report.text)
        self.assertIn("&lt;script&gt;synthetic_xss_marker()",report.text)
        for response in (quick,report,self.owner.get(api),self.owner.get("/guest/history")):
            self.assertEqual(response.headers["cache-control"],"no-store")
            self.assertIn("noindex",response.headers["x-robots-tag"])
            self.assertEqual(response.headers["referrer-policy"],"no-referrer")
            self.assertEqual(response.headers["x-frame-options"],"DENY")
        self.assertIn("script-src 'self'",report.headers["content-security-policy"])

    def test_existing_attempt_rejects_changed_ai_consent(self):
        from app.modules.interviews.guest import state_of
        # Capability flag only; no AI request is issued by the create route.
        self.app.state.guest_agents=object()
        self.owner.get("/guest/setup")
        payload=self.payload()
        payload["live"]=True
        first=self.owner.post(API,headers=WRITE,json=payload)
        self.assertEqual(first.status_code,201)
        sid=first.json()["url"].rsplit("/",1)[-1]
        self.assertEqual(self.owner.post(API,headers=WRITE,json=payload).status_code,201)
        payload["live"]=False
        changed=self.owner.post(API,headers=WRITE,json=payload)
        self.assertEqual(changed.status_code,409)
        with self.app.state.session_factory() as db:
            self.assertTrue(state_of(db.get(GuestInterview,sid))["live"])

    def test_replay_without_ai_provider_cannot_enable_ai(self):
        from app.modules.interviews.guest import state_of
        self.owner.get("/guest/setup")
        payload=self.payload()
        payload["live"]=True
        first=self.owner.post(API,headers=WRITE,json=payload)
        self.assertEqual(first.status_code,201)
        sid=first.json()["url"].rsplit("/",1)[-1]
        with self.app.state.session_factory() as db:
            self.assertFalse(state_of(db.get(GuestInterview,sid))["live"])
        # Requesting AI when unavailable has no effective opt-in. A later
        # replay with the provider now available cannot silently enable AI.
        self.app.state.guest_agents=object()
        self.assertEqual(self.owner.post(API,headers=WRITE,json=payload).status_code,409)

    def test_explicit_logout_drops_unclaimed_guest_cookie(self):
        self.account(self.owner,"sharedbrowserfirst")
        sid,api=self.finish()
        self.assertTrue(self.owner.cookies.get("ic_guest"))
        logout=self.owner.post("/api/v1/auth/logout",headers=WRITE,json={})
        self.assertEqual(logout.status_code,200)
        self.assertFalse(self.owner.cookies.get("ic_guest"))
        # A new account using the same browser must not inherit the
        # previous unclaimed transcript or be able to attach that report.
        self.account(self.owner,"sharedbrowsersecond")
        self.assertEqual(self.owner.get(api).status_code,404)
        self.assertEqual(self.owner.post(api+"/claim",headers=WRITE,json={}).status_code,404)

    def test_creation_is_rate_limited_and_duplicate_is_idempotent(self):
        self.owner.get("/guest/setup")
        initial=self.payload()
        first=self.owner.post(API,headers=WRITE,json=initial)
        self.assertEqual(first.status_code,201)
        self.assertEqual(self.owner.post(API,headers=WRITE,json=initial).json(),first.json())
        for _ in range(11):
            self.assertEqual(self.owner.post(API,headers=WRITE,json=self.payload()).status_code,201)
        self.assertEqual(self.owner.post(API,headers=WRITE,json=self.payload()).status_code,429)
        with self.app.state.session_factory() as db:
            self.assertEqual(db.scalar(select(func.count(GuestInterview.id))),12)


if __name__=="__main__":
    unittest.main()
