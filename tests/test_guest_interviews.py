import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select

from app.connected_web import create_connected_app
from app.db.models import Base, Category, GuestInterview, InterviewSession, InterviewTurn, User, utcnow
from app.integrations.guest_agents import Accuracy, Clarity, FollowUp, LocalAgents, TurnReview, CoachingSelection, CoachingChoice
from app.modules.auth.service import issue_session


ORIGIN = "https://testserver"
WRITE_HEADERS = {"Origin": ORIGIN}


class FixtureAgents(LocalAgents):
    async def run(self, name, context, schema):
        if name=="coaching":
            return CoachingChoice(excerpt_index=0,action="clarify_action",criterion_index=-1)
        if name != "turn":
            raise AssertionError("Only one inference per turn is allowed")
        return TurnReview(
            q="" if context["finished"] else f"How would you verify the result of {len(context['previous_questions'])} attempts?",
            criteria=[] if context["finished"] else ["States a check", "Explains the expected result"],
            evidence=[context["answer"][:12] for criterion in context["criteria"]],
            tip="State your action before the outcome.",
        )


class GuestInterviewsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / "preview.sqlite"
        engine = create_engine("sqlite:///" + path.as_posix())
        Base.metadata.create_all(engine)
        engine.dispose()
        self.app = create_connected_app(path, ORIGIN)
        self.app.state.guest_agents = None
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.app.state.engine.dispose)
        with self.app.state.session_factory.begin() as db:
            db.add(Category(id=1, slug="data-analyst", name="Data Analyst"))
        self.client = TestClient(self.app, base_url=ORIGIN)
        self.addCleanup(self.client.close)

    def open(self, client=None, live=False, duration=60):
        client = client or self.client
        payload = {"attempt": str(uuid4()), "role": 1, "level": "entry", "focus": "balanced",
                   "article": "clear-wording", "live": live, "duration_seconds":duration}
        self.assertEqual(client.get("/guest/setup?article=clear-wording&role=1").status_code, 200)
        response = client.post("/api/v1/guest-interviews", json=payload, headers=WRITE_HEADERS)
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()["url"].rsplit("/", 1)[-1]
        endpoint="/api/v1/guest-interviews/" + result
        self.assertEqual(client.post(endpoint+"/begin",headers=WRITE_HEADERS,json={}).status_code,200)
        return result, endpoint

    def test_stitch_focus_area_is_single_and_saved(self):
        import json
        self.client.get("/guest/setup?role=1")
        payload={"attempt":str(uuid4()),"role":1,"level":"student","focus":"behavioral",
                 "focus_tracks":["behavioral-star"],"duration_seconds":300}
        response=self.client.post("/api/v1/guest-interviews",json=payload,headers=WRITE_HEADERS)
        self.assertEqual(response.status_code,201,response.text)
        key=response.json()["url"].rsplit("/",1)[-1]
        with self.app.state.session_factory() as db:
            state=json.loads(db.get(GuestInterview,key).state)
        self.assertEqual(state["focus_tracks"],["behavioral-star"])
        self.assertEqual(state["focus"],"behavioral")
        self.assertEqual(len(state["questions"]),6)
        self.assertEqual([q["kind"] for q in state["questions"]],["core","follow-up"]*3)
        changed=dict(payload,focus_tracks=["stakeholder"])
        self.assertEqual(self.client.post("/api/v1/guest-interviews",json=changed,headers=WRITE_HEADERS).status_code,409)
        for invalid_tracks in (["unsupported"],["behavioral-star","stakeholder"]):
            invalid=dict(payload,attempt=str(uuid4()),focus_tracks=invalid_tracks)
            self.assertEqual(self.client.post("/api/v1/guest-interviews",json=invalid,headers=WRITE_HEADERS).status_code,422)

    def test_camera_motion_is_private_observation_and_does_not_change_score(self):
        import json
        from app.modules.interviews.guest_report_view import observation_data, report_values
        from app.modules.interviews.guest import score_for
        from copy import deepcopy
        identifier,url=self.open()
        answer={"index":0,"text":"I explained the result and checked the evidence.","capture":"voice","duration_ms":6000,"lighting":"moderate","camera_motion":"movement"}
        invalid=dict(answer,camera_motion="happy")
        self.assertEqual(self.client.post(url+"/answer",headers=WRITE_HEADERS,json=invalid).status_code,422)
        response=self.client.post(url+"/answer",headers=WRITE_HEADERS,json=answer)
        self.assertEqual(response.status_code,200,response.text)
        with self.app.state.session_factory() as db:
            saved=json.loads(db.get(GuestInterview,identifier).state)
        self.assertEqual(saved["answers"][0]["camera_motion"],"movement")
        original=deepcopy(saved);original["answers"][0].pop("camera_motion")
        self.assertEqual(score_for(saved),score_for(original))
        obs=observation_data(saved)
        self.assertEqual(obs["motions"],{"steady":0,"movement":1})
        self.assertEqual(obs["points"][0]["motion"],"movement")
        self.assertEqual(observation_data(original)["motions"],{"steady":0,"movement":0})
        detail=report_values(saved,None,"role=1",identifier,{})
        self.assertIn("0 steady / 1 movement",detail["CAMERA_METRICS"])
        self.assertIn("movement observed",detail["CAMERA_EVIDENCE"])
        self.assertIn("not posture, gaze or facial motion",detail["CAMERA_METRICS"])
        self.assertNotIn("camera_motion",self.client.get("/guest/score/"+identifier).text)

    def test_exact_score_chart_has_real_pace_without_transcript(self):
        import json
        from html import unescape
        import re
        identifier,url=self.open()
        phrase="I checked the result and explained the reason."
        for index in range(3):
            response=self.client.post(url+"/answer",headers=WRITE_HEADERS,json={"index":index,"text":phrase,"capture":"voice","duration_ms":6000})
            self.assertEqual(response.status_code,200,response.text)
        page=self.client.get("/guest/score/"+identifier).text
        data=json.loads(unescape(re.search(r'data-chart="([^"]+)"',page).group(1)))
        self.assertEqual(len(data["points"]),3)
        self.assertEqual(data["points"][0]["pace"],80)
        self.assertEqual(data["points"][0]["seconds"],6)
        self.assertNotIn(phrase,page)

    def test_exact_signup_only_shows_owned_finished_report_context(self):
        first,url=self.open()
        self.assertNotIn('data-has-report="true"',self.client.get("/register?view=guest-report&id="+first).text)
        for index in range(3):
            r=self.client.post(url+"/answer",headers=WRITE_HEADERS,json={"index":index,"text":"I explained my verified result.","capture":"voice"})
            self.assertEqual(r.status_code,200,r.text)
        page=self.client.get("/register?view=guest-report&id="+first).text
        self.assertIn('data-has-report="true"',page)
        self.assertIn("Data Analyst",page)
        self.assertIn("/guest/score/"+first,page)
        self.assertNotIn("I explained my verified result.",page)
        other=TestClient(self.app,base_url=ORIGIN)
        try:
            denied=other.get("/register?view=guest-report&id="+first).text
            self.assertIn('data-has-report="false"',denied)
            self.assertNotIn("/guest/score/"+first,denied)
            self.assertNotIn("Data Analyst",denied)
        finally:other.close()

    def test_login_remember_me_controls_cookie_persistence(self):
        email="remember-qa@example.com"
        pwd="Remember-QA-password-123!"
        reg=self.client.post("/api/v1/auth/register",headers=WRITE_HEADERS,json={"name":"Remember QA","email":email,"password":pwd})
        code=self.app.state.mailer.messages[-1][1]
        verify=self.client.post("/api/v1/auth/verify",headers=WRITE_HEADERS,json={"email":email,"challenge_id":reg.json()["challenge_id"],"code":code})
        self.assertEqual(verify.status_code,200)
        for remember in (False,True):
            login=self.client.post("/api/v1/auth/login",headers=WRITE_HEADERS,json={"email":email,"password":pwd,"remember_me":remember})
            self.assertEqual(login.status_code,200,login.text)
            cookie=next(x for x in login.headers.get_list("set-cookie") if x.startswith("ic_session="))
            self.assertEqual("Max-Age=43200" in cookie,remember)
            self.assertIn("HttpOnly",cookie)
            self.assertIn("Secure",cookie)
            self.assertIn("SameSite=strict",cookie)

    def test_setup_enables_configured_ai_feedback_by_default(self):
        self.app.state.guest_agents = FixtureAgents("test")
        setup = self.client.get("/guest/setup?role=1").text
        self.assertIn('type="hidden" name="live" value="yes"', setup)
        self.assertIn("AI feedback is included.", setup)
        self.assertNotIn('type="checkbox" name="live"', setup)
        self.app.state.guest_agents = None
        fallback = self.client.get("/guest/setup?role=1").text
        self.assertNotIn('name="live"', fallback)
        self.assertNotIn("AI feedback is included.", fallback)

    def test_guest_signup_claim_and_history(self):
        self.assertIn('/guest/setup', self.client.get("/").text)
        self.assertEqual(self.client.get("/learning-hub/sql/joins", follow_redirects=False).headers["location"], "/articles")
        self.assertIn("Practise this skill", self.client.get("/articles/clear-wording").text)
        identifier, url = self.open()
        self.assertIn("microphone=(self)", self.client.get(f"/guest/studio/{identifier}").headers["Permissions-Policy"])
        text = "I wrote a checklist for the next shift and compared repeat requests."
        for index in range(3):
            data = {"index": index, "text": text,"capture":"voice"}
            response = self.client.post(url+"/answer", headers=WRITE_HEADERS, json=data)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["answered"], index+1)
            self.assertEqual(self.client.post(url+"/answer", headers=WRITE_HEADERS, json=data).json()["answered"], index+1)
        score = self.client.get(f"/guest/score/{identifier}")
        self.assertIn("Reference coverage", score.text)
        self.assertIn("Not measured", score.text)
        self.assertNotIn("{{SIGNAL_", score.text)
        self.assertNotIn("138 WPM", score.text)
        self.assertIn("/register?view=guest-report", score.text)
        self.assertNotIn(text, score.text)
        self.assertEqual(self.client.post(url+"/claim", headers=WRITE_HEADERS, json={}).status_code, 401)
        self.assertEqual(self.client.get(f"/guest/report/{identifier}", follow_redirects=False).status_code, 303)

        email = "tester@example.com"
        signup = self.client.post("/api/v1/auth/register", headers=WRITE_HEADERS,
                                  json={"email": email, "name": "Tester", "password": "Test-Password-15"})
        code = self.app.state.mailer.messages[-1][1]
        verify = self.client.post("/api/v1/auth/verify", headers=WRITE_HEADERS,
                                  json={"email": email, "challenge_id": signup.json()["challenge_id"], "code": code})
        self.assertEqual(verify.status_code, 200, verify.text)
        login = self.client.post("/api/v1/auth/login", headers=WRITE_HEADERS,
                                 json={"email": email, "password": "Test-Password-15"})
        self.assertEqual(login.status_code, 200, login.text)
        self.assertEqual(self.client.get("/api/v1/auth/session-status").json(),{"authenticated":True})
        self.assertIn(f'/guest/score/{identifier}?open=1', self.client.get(f"/login?view=guest-report&id={identifier}").text)
        target = self.client.post(url+"/claim", headers=WRITE_HEADERS, json={}).json()["url"]
        self.assertEqual(self.client.post(url+"/claim", headers=WRITE_HEADERS, json={}).json()["url"], target)
        self.assertIn(text, self.client.get(target).text)
        self.assertIn("Full Interview Report", self.client.get(target).text)
        self.assertNotIn("138 WPM", self.client.get(target).text)
        self.assertNotIn("{{SIGNAL_", self.client.get(target).text)
        self.assertIn(target, self.client.get("/interview/history").text)
        self.assertIn(target, self.client.get("/guest/history").text)
        archive_preview=self.client.get(f"/guest/score/{identifier}?preview=1",follow_redirects=False)
        self.assertEqual(archive_preview.status_code,200)
        self.assertIn('id="guest-score"',archive_preview.text)
        self.assertIn('id="saved-report-link"',archive_preview.text)
        self.assertNotIn(text,archive_preview.text)
        self.assertEqual(self.client.get(f"/guest/score/{identifier}",follow_redirects=False).status_code,303)
        with TestClient(self.app,base_url=ORIGIN) as visitor:
            self.assertEqual(visitor.get(f"/guest/score/{identifier}?preview=1").status_code,404)
        progress_page=self.client.get("/my-progress")
        self.assertEqual(progress_page.status_code,200)
        self.assertIn(target,progress_page.text)
        self.assertIn("My progress",progress_page.text)
        self.assertIn("Captured answers",progress_page.text)
        self.assertNotIn("Average practice score",progress_page.text)

        self.assertIn('data-destination="/guest/history"', self.client.get("/login?view=guest-history").text)

        with self.app.state.session_factory.begin() as db:
            self.assertEqual(db.scalar(select(func.count(InterviewSession.id))), 1)
            self.assertEqual(db.scalar(select(func.count(InterviewTurn.id))), 6)
            self.assertIsNotNone(db.get(GuestInterview, identifier).claimed_session_id)
            outsider = User(email="outsider@example.com", name="Other", password_hash="unused", verified_at=utcnow())
            db.add(outsider)
            db.flush()
            token = issue_session(db, outsider)
        with TestClient(self.app, base_url=ORIGIN) as outsider:
            self.assertEqual(outsider.get(url).status_code, 404)
            outsider.cookies.set("ic_session", token)
            self.assertEqual(outsider.get(target).status_code, 404)
            self.assertNotIn(target, outsider.get("/guest/history").text)
            self.assertNotIn(target, outsider.get("/my-progress").text)

    def test_live_review_keeps_article_questions(self):
        self.app.state.guest_agents = FixtureAgents("test")
        _, url = self.open(live=True)
        response = self.client.post(url+"/answer", headers=WRITE_HEADERS,
                                    json={"index": 0, "text": "I described the change and how to verify it.","capture":"voice"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["source"], "reference")
        self.assertFalse(response.json()["waiting"])
        self.assertEqual(response.json()["reviewing"], 1)
        with self.app.state.session_factory() as db:
            from app.modules.interviews.guest import state_of
            state = state_of(db.get(GuestInterview, url.rsplit("/", 1)[-1]))
            row=state["answers"][0]
            self.assertEqual(state["questions"][1]["source"],"reference")
            self.assertEqual(state["questions"][2]["source"],"reference")
            self.assertTrue(state["questions"][2]["extended_rule"].startswith("article-clear-wording:"))
            self.assertEqual(row["review_source"], "reference")
            self.assertTrue(row["clarity"]["feedback"].startswith("State your action before the outcome."))


    def test_live_model_unavailable_preserves_reference_answers(self):
        class Unavailable(LocalAgents):
            async def run(self, name, context, schema):
                return None
        self.app.state.guest_agents = Unavailable("test")
        identifier, url = self.open(live=True)
        for index in range(3):
            response = self.client.post(url+"/answer", headers=WRITE_HEADERS,
                json={"index": index, "text": "I check records and verify the result.","capture":"voice"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["answered"], index+1)
        self.assertIn("Reference coverage", self.client.get(f"/guest/score/{identifier}").text)
        self.assertTrue(self.client.get(url).json()["waiting"])
        import asyncio
        from datetime import timedelta
        from app.modules.interviews import guest
        from app.modules.interviews.guest_routes import recover_pending_reviews
        for attempt in (2,3):
            with self.app.state.session_factory() as db:
                item=db.get(GuestInterview,identifier)
                state=guest.state_of(item)
                for row in state["answers"]:
                    row["review_until"]=(utcnow()-timedelta(seconds=1)).isoformat()
                guest.save_state(db,item,state,guest.review_deadline(state))
            asyncio.run(recover_pending_reviews(self.app.state.session_factory,self.app.state.guest_agents))
        self.assertFalse(self.client.get(url).json()["waiting"])
        with self.app.state.session_factory() as db:
            state=guest.state_of(db.get(GuestInterview,identifier))
            self.assertEqual(len(state["answers"]),3)
            self.assertTrue(all(row["review_source"]=="reference" and "review_job_until" not in row for row in state["answers"]))

    def test_invalid_model_output_does_not_replace_reference_question_or_score(self):
        class Repeating(LocalAgents):
            async def run(self, name, context, schema):
                if name=="coaching":
                    return CoachingChoice(excerpt_index=5,action="give_example",criterion_index=-1)
                return TurnReview(q=context["question"],
                    criteria=["exact quote", "checklist item"], evidence=["invented evidence"]*len(context["criteria"]),
                    tip="Add a concrete example.")
        self.app.state.guest_agents = Repeating("test")
        identifier, url = self.open(live=True)
        result = self.client.post(url+"/answer", headers=WRITE_HEADERS,
            json={"index":0,"text":"I verify the source records and compare results.","capture":"voice"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["source"], "reference")
        with self.app.state.session_factory() as db:
            from app.modules.interviews.guest import state_of
            row = state_of(db.get(GuestInterview, identifier))["answers"][0]
            self.assertEqual(row["review_source"], "reference")
            self.assertNotIn("invented evidence", str(row["coverage"]))

    def test_background_review_preserves_later_answers_and_claim(self):
        from app.modules.interviews import guest
        from app.modules.interviews.guest_routes import AnswerInput
        from datetime import timedelta
        identifier, url = self.open()
        first = self.client.post(url+"/answer", headers=WRITE_HEADERS,
            json={"index":0,"text":"I checked and verified the data.","capture":"voice"})
        self.assertEqual(first.status_code,200)
        deadline = utcnow()+timedelta(seconds=60)
        with self.app.state.session_factory() as db:
            item=db.get(GuestInterview, identifier)
            state=guest.state_of(item)
            state["answers"][0]["review_until"]=deadline.isoformat()
            guest.save_state(db,item,state,deadline)
        second = self.client.post(url+"/answer",headers=WRITE_HEADERS,
            json={"index":1,"text":"I compared the records.","capture":"voice"})
        self.assertEqual(second.status_code,200)
        self.assertEqual(second.json()["answered"],2)
        self.assertFalse(second.json()["waiting"])
        self.assertEqual(self.client.post(url+"/finish",headers=WRITE_HEADERS,json={}).status_code,200)
        with self.app.state.session_factory.begin() as db:
            user=User(email="sync@example.com",name="Sync QA",password_hash="unused",verified_at=utcnow())
            db.add(user);db.flush();token=issue_session(db,user)
        self.client.cookies.set("ic_session",token)
        claim=self.client.post(url+"/claim",headers=WRITE_HEADERS,json={})
        self.assertEqual(claim.status_code,200,claim.text)
        guest.merge_review(self.app.state.session_factory,identifier,0,deadline.isoformat(),
            {"clarity":{"evidence":"","feedback":"Explain how you verified the data."},"improvement":"Add a specific example."})
        with self.app.state.session_factory() as db:
            item=db.get(GuestInterview,identifier);state=guest.state_of(item)
            self.assertIsNotNone(item.claimed_session_id)
            self.assertEqual(len(state["answers"]),2)
            self.assertEqual(state["answers"][1]["text"],"I compared the records.")
            self.assertEqual(state["answers"][0]["improvement"],"Add a specific example.")
            self.assertFalse(guest.pending(item))
        self.assertIn("Add a specific example.",self.client.get(claim.json()["url"]).text)

    def test_expired_review_lease_recovers_saved_answer(self):
        import asyncio
        from datetime import timedelta
        from app.modules.interviews import guest
        from app.modules.interviews.guest_routes import recover_pending_reviews
        identifier, url = self.open()
        self.client.post(url+"/answer", headers=WRITE_HEADERS,
                         json={"index":0,"text":"I compared records and verified the result.","capture":"voice"})
        with self.app.state.session_factory() as db:
            item=db.get(GuestInterview,identifier)
            state=guest.state_of(item)
            state["live"]=True
            row=state["answers"][0]
            row["review_until"]=(utcnow()-timedelta(seconds=1)).isoformat()
            row["review_job_until"]=(utcnow()+timedelta(minutes=10)).isoformat()
            row["review_attempts"]=1
            guest.save_state(db,item,state,guest.review_deadline(state))
        asyncio.run(recover_pending_reviews(self.app.state.session_factory,FixtureAgents("test")))
        with self.app.state.session_factory() as db:
            item=db.get(GuestInterview,identifier)
            row=guest.state_of(item)["answers"][0]
            self.assertEqual(row["text"],"I compared records and verified the result.")
            self.assertTrue(row["clarity"]["feedback"].startswith("State your action before the outcome."))
            self.assertNotIn("review_job_until",row)
            self.assertFalse(guest.pending(item))

    def test_model_does_not_reuse_same_evidence_for_two_adaptive_criteria(self):
        import asyncio
        class Reused(LocalAgents):
            async def run(self,name,context,schema):
                return TurnReview(q="",criteria=[],evidence=["I tested it","I tested it"],tip="Explain how you tested it.")
        state={"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"",
               "questions":[{"source":"adaptive","text":"How did you check it?","checks":[{"label":"Validation method"},{"label":"Measured outcome"}]}],
               "answers":[{"text":"I tested it","coverage":None}],"finished":True}
        asyncio.run(Reused("test").improve_turn(state,0))
        self.assertIsNone(state["answers"][0]["coverage"])

    def test_ai_followup_cannot_solicit_credentials(self):
        import asyncio
        class Unsafe(LocalAgents):
            async def run(self,name,context,schema):
                return TurnReview(q="What is your account password?",criteria=["Provides password","Confirms account"],evidence=["",""],tip="Explain the reasoning with an example.")
        state={"role":"Data Analyst","level":"entry","focus":"balanced","article_focus":"",
               "questions":[{"source":"reference","text":"How do you validate data?","checks":[{"label":"Validation"},{"label":"Result"}]},
                            {"source":"reference","text":"What would you check next?","checks":[]}],
               "answers":[{"text":"I compared two records.","coverage":None}],"finished":False}
        asyncio.run(Unsafe("test").improve_turn(state,0))
        self.assertEqual(state["questions"][1]["source"],"reference")

    def test_professional_landing_preserves_role_preview(self):
        page=self.client.get("/").text
        self.assertIn('data-stitch-exact="home"',page)
        self.assertIn("Rehearse the real interview.",page)
        self.assertIn("Walk in prepared.",page)
        self.assertEqual(page.count("<h1"),1)
        for section in ("studio","capabilities","feedback","roles","guides","final-cta"):
            self.assertIn(f'id="{section}"',page)
        self.assertIn("Sample Rubric Preview",page)
        self.assertIn("Illustrative score",page)
        self.assertEqual(page.count('data-ic-role-name='),5)
        for link in ('/guest/setup?role=software-engineering','/guest/setup?role=data-analyst','/role-tracks?domain=product-finance','/role-tracks?domain=support-health'):
            self.assertIn(f'href="{link}"',page)
        for href in ("/guest/setup","/guest/setup?duration=300","/guest/setup?duration=900","/register","/login","/articles","/privacy","/terms"):
            self.assertIn(f'href="{href}"',page)
        self.assertIn('stitch-home-exact-tailwind.css',page)
        self.assertNotIn('cdn.tailwindcss.com',page)
        self.assertNotIn('fonts.googleapis.com',page)
        self.assertIn('data-account-state="guest"',page)
        self.assertNotIn('data-ic-session-link hidden',page)
        self.assertIn('id="connected-login"',self.client.get("/login").text)
        self.assertIn('id="connected-verify"',self.client.get("/verify-email").text)
        status=self.client.get("/api/v1/auth/session-status")
        self.assertEqual(status.json(),{"authenticated":False})
        self.assertEqual(status.headers["cache-control"],"no-store")

    def test_auth_displays_only_available_signup_and_login_controls(self):
        for path in ("/login", "/register"):
            page = self.client.get(path).text
            self.assertNotIn("ic-oauth-unavailable", page, path)
            self.assertNotIn("Email only - social unavailable", page, path)
        register = self.client.get("/register").text
        self.assertNotIn('id="focus-track"', register)
        self.assertIn('id="agree-terms"', register)
        self.assertIn('id="connected-register"', register)

    def test_known_guest_navbar_is_correct_before_javascript(self):
        for route in ("/", "/features", "/articles", "/articles/star", "/guest/setup", "/help"):
            with self.subTest(route=route):
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                header = response.text.split("<header",1)[1].split("</header>",1)[0]
                self.assertIn('data-account-state="guest"', header)
                self.assertNotIn("data-ic-session-link hidden", header)
                self.assertIn("data-account-checking", header)
                self.assertRegex(header, r'<span[^>]*data-account-checking[^>]*\bhidden\b')
                self.assertNotIn("data-account-toggle", header)
                self.assertEqual(response.headers["cache-control"], "no-store")
                self.assertEqual(int(response.headers["content-length"]), len(response.content))

    def test_cookie_present_public_navbar_waits_for_verification(self):
        # A nonempty but unverified cookie must never grant an account identity.
        self.client.cookies.set("ic_session", "synthetic-invalid")
        for route in ("/", "/features", "/articles", "/articles/star", "/help"):
            with self.subTest(route=route):
                header = self.client.get(route).text.split("<header",1)[1].split("</header>",1)[0]
                self.assertIn('data-account-state="pending"', header)
                self.assertIn("data-ic-session-link hidden", header)
                self.assertNotIn("data-account-toggle", header)
        self.assertFalse(self.client.get("/api/v1/auth/navbar").json()["authenticated"])

    def test_shared_nav_exposes_both_actions_on_mobile(self):
        for route in ("/", "/articles", "/guest/setup", "/help", "/login", "/register"):
            page = self.client.get(route).text
            header = page[page.index("data-shared-navbar"):page.index("</header>", page.index("data-shared-navbar"))]
            if route in {"/", "/articles", "/help"}:
                # Original responsive Stitch nav uses one shared action group.
                self.assertIn("ic-exact-account-actions",header)
                self.assertIn("Sign In",header)
                self.assertIn("Start Free Session",header)
                self.assertNotIn("data-ic-session-link hidden",header)
                self.assertNotIn("data-ic-signup-link",header)
                continue
            if route == "/guest/setup":
                self.assertNotIn("data-ic-session-link hidden",header)
                self.assertIn("Start Session",header)
                self.assertIn("ic-shared-desktop",header)
                self.assertNotIn("data-ic-signup-link",header)
                continue
            if route == "/login":
                self.assertIn("Back to home",header)
                self.assertIn("Create Account",header)
                self.assertNotIn("Get Started",header)
                continue
            if route == "/register":
                self.assertIn("header-signin-link",header)
                self.assertIn("Back to home",header)
                self.assertIn("Sign In",header)
                self.assertNotIn("Get Started",header)
                continue
            mobile = header[header.index("ic-shared-mobile"):header.index('id="ic-shared-menu"')]
            self.assertIn("ic-mobile-account-link", mobile, route)
            self.assertIn("Sign In</a>", mobile, route)
            self.assertIn("Get Started</span>", mobile, route)
            self.assertEqual(header.count("data-ic-session-link"), 3, route)
            self.assertNotIn("data-ic-signup-link", header, route)

    def test_guest_public_pages_have_skip_destination(self):
        for path in ("/", "/guest/setup", "/articles", "/articles/common-mistakes"):
            page = self.client.get(path).text
            self.assertEqual(page.count('id="main"'), 1, path)
            self.assertIn('href="#main"', page, path)

    def test_public_device_help_matches_guest_voice_workflow(self):
        permissions = self.client.get("/interview/permissions").text
        devices = self.client.get("/interview/devices").text
        self.assertNotIn("Type instead", permissions)
        self.assertNotIn("Find a topic", devices)
        self.assertIn("Open interview setup", devices)
        for path in ("/privacy", "/terms", "/contact", "/interview/permissions", "/interview/devices"):
            self.assertNotIn('<header class="screen-mobile-bar', self.client.get(path).text, path)

    def test_landing_shows_feedback_before_role_catalog(self):
        page = self.client.get("/").text
        self.assertIn("Walk in prepared.", page)
        self.assertLess(page.index('id="feedback"'), page.index('id="roles"'))
        self.assertIn("Voice Interview Studio",page)

    def test_original_articles_and_matching_questions(self):
        from app.modules.interviews.guest_content import ARTICLES, fallback_questions
        catalog=self.client.get("/articles")
        self.assertEqual(catalog.status_code,200)
        for slug,article in ARTICLES.items():
            self.assertIn("/articles/"+slug,catalog.text)
            reader=self.client.get("/articles/"+slug)
            self.assertEqual(reader.status_code,200)
            self.assertIn("/guest/setup?article="+slug,reader.text)
            self.assertNotIn("{{TOPICS}}",reader.text)
            self.assertIn("Check outline",reader.text)
        q=fallback_questions("data-analyst","balanced","caching")
        self.assertEqual(len(q),3)
        self.assertIn("stampede",q[0]["text"])
        self.assertEqual(self.client.get("/articles/missing").status_code,404)

    def test_answer_clock_waits_for_speech_and_cannot_restart(self):
        from app.modules.interviews import guest
        identifier, api = self.open(duration=300)
        initial=self.client.get(api).json()
        self.assertFalse(initial.get("turn_clock_running",True))
        self.assertEqual(initial["turn_remaining_ms"],50000)
        self.assertGreater(initial["answer_wait_remaining_ms"],0)
        self.assertIn('id="guest-role-search"', self.client.get("/guest/setup").text)
        start=self.client.post(api+"/turn-start",json={"index":0},headers=WRITE_HEADERS)
        self.assertEqual(start.status_code,200,start.text)
        self.assertTrue(start.json()["turn_clock_running"])
        with self.app.state.session_factory() as db:
            first=guest.state_of(db.get(GuestInterview,identifier))["turn_deadline"]
        self.assertEqual(self.client.post(api+"/turn-start",json={"index":0},headers=WRITE_HEADERS).status_code,200)
        with self.app.state.session_factory() as db:
            self.assertEqual(guest.state_of(db.get(GuestInterview,identifier))["turn_deadline"],first)
        next_turn=self.client.post(api+"/answer",json={"index":0,"text":"I checked data quality.","capture":"voice"},headers=WRITE_HEADERS)
        self.assertEqual(next_turn.status_code,200)
        self.assertFalse(next_turn.json()["turn_clock_running"])
        self.assertEqual(next_turn.json()["turn_remaining_ms"],50000)
        self.assertEqual(self.client.post(api+"/turn-start",json={"index":0},headers=WRITE_HEADERS).status_code,409)

    def test_data_analyst_v3_spoken_answer_and_report_are_versioned(self):
        from app.modules.interviews import guest
        self.client.get("/guest/setup")
        body={"attempt":str(uuid4()),"role":1,"level":"entry","focus":"balanced",
              "article":"","live":False,"duration_seconds":60}
        created=self.client.post("/api/v1/guest-interviews",json=body,headers=WRITE_HEADERS)
        self.assertEqual(created.status_code,201,created.text)
        identifier=created.json()["url"].split("/")[-1]
        api="/api/v1/guest-interviews/"+identifier
        begin=self.client.post(api+"/begin",json={},headers=WRITE_HEADERS)
        self.assertEqual(begin.status_code,200)
        self.assertEqual(begin.json()["turn_remaining_ms"],20000)
        self.assertFalse(begin.json()["turn_clock_running"])
        self.assertEqual(self.client.post(api+"/turn-start",json={"index":0},headers=WRITE_HEADERS).status_code,200)
        wrong="COUNT(*) counts only non-null scores; COUNT(score) counts all rows."
        voice={"index":0,"text":wrong,"capture":"voice","duration_ms":3000}
        first=self.client.post(api+"/answer",json=voice,headers=WRITE_HEADERS)
        self.assertEqual(first.status_code,200,first.text)
        self.assertEqual(self.client.post(api+"/answer",json=voice,headers=WRITE_HEADERS).json()["answered"],1)
        with self.app.state.session_factory() as db:
            state=guest.state_of(db.get(GuestInterview,identifier))
            self.assertEqual(state["answers"][0]["text"],wrong)
            self.assertEqual(state["answers"][0]["coverage"]["score"],0)
            self.assertEqual(state["answers"][0]["coverage"]["rubric_version"],"data-analyst-reference-v4")
            self.assertTrue(state["questions"][1]["text"].startswith("Let's try another SQL scenario."))
        second="Use a LEFT JOIN from candidates to interviews to keep every candidate. When no match exists, the right-side interview ID is NULL. COUNT(interview.id) counts matching interview IDs only."
        self.assertEqual(self.client.post(api+"/answer",json={"index":1,"text":second,"capture":"voice"},headers=WRITE_HEADERS).status_code,200)
        self.client.post(api+"/finish",headers=WRITE_HEADERS,json={})
        score=self.client.get("/guest/score/"+identifier)
        self.assertEqual(score.status_code,200)
        self.assertIn("Reference coverage",score.text)
        with self.app.state.session_factory() as db:
            state=guest.state_of(db.get(GuestInterview,identifier))
            self.assertEqual(state["answers"][1]["coverage"]["score"],100)
            self.assertEqual(guest.score_for(state)["value"],50)
            self.assertTrue(state["finished"])

    def test_software_engineer_v3_reference_interview_persists_all_three_turns(self):
        from app.modules.interviews import guest
        with self.app.state.session_factory.begin() as db:
            db.add(Category(id=2,slug="software-engineering",name="Software Engineer"))
        self.client.get("/guest/setup")
        created=self.client.post("/api/v1/guest-interviews",json={"attempt":str(uuid4()),"role":2,
            "level":"entry","focus":"balanced","article":"","live":False,"duration_seconds":60},headers=WRITE_HEADERS)
        self.assertEqual(created.status_code,201,created.text)
        identifier=created.json()["url"].split("/")[-1]
        api="/api/v1/guest-interviews/"+identifier
        self.assertEqual(self.client.post(api+"/begin",json={},headers=WRITE_HEADERS).status_code,200)
        turns=["Allow negative seat requests and increase inventory. No validation before mutation.",
               "Test a score of 80 and assert the applicant is eligible.",
               "Mark the last passing commit as good and the current failing commit as bad. Run git bisect to narrow down the range. Run the failing test on each intermediate commit and confirm the first bad commit."]
        for i,text in enumerate(turns):
            result=self.client.post(api+"/answer",headers=WRITE_HEADERS,json={"index":i,"text":text,"capture":"voice"})
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.json()["answered"],i+1)
        with self.app.state.session_factory() as db:
            state=guest.state_of(db.get(GuestInterview,identifier))
            self.assertEqual([a["coverage"]["score"] for a in state["answers"]],[0,100,100])
            self.assertTrue(all(a["coverage"]["rubric_version"]=="software-engineer-reference-v4" for a in state["answers"]))
            self.assertEqual(guest.score_for(state)["value"],67)
            self.assertEqual(state["answers"][0]["text"],turns[0])
            self.assertTrue(state["finished"])
        score=self.client.get("/guest/score/"+identifier)
        self.assertEqual(score.status_code,200)
        self.assertIn("Reference coverage",score.text)

    def test_timed_voice_call_and_timeout_without_fabricated_answer(self):
        import uuid
        from datetime import timedelta
        from app.modules.interviews import guest
        self.client.get("/guest/setup")
        body={"attempt":str(uuid.uuid4()),"role":1,"level":"entry","focus":"balanced",
              "article":"","live":False,"duration_seconds":60}
        start=self.client.post("/api/v1/guest-interviews",json=body,headers=WRITE_HEADERS)
        self.assertEqual(start.status_code,201,start.text)
        identifier=start.json()["url"].split("/")[-1];api="/api/v1/guest-interviews/"+identifier
        self.assertEqual(self.client.post(api+"/answer",json={"index":0,"text":"Typed answer"},headers=WRITE_HEADERS).status_code,409)
        begin=self.client.post(api+"/begin",json={},headers=WRITE_HEADERS)
        self.assertEqual(begin.status_code,200,begin.text);self.assertGreater(begin.json()["turn_remaining_ms"],0)
        self.assertEqual(self.client.post(api+"/answer",json={"index":0,"text":"Typed answer"},headers=WRITE_HEADERS).status_code,422)
        voice={"index":0,"text":"I check source records and compare results.","capture":"voice","duration_ms":2500}
        first=self.client.post(api+"/answer",json=voice,headers=WRITE_HEADERS)
        self.assertEqual(first.status_code,200,first.text);self.assertEqual(first.json()["answered"],1)
        self.assertEqual(self.client.post(api+"/skip",json={"index":1},headers=WRITE_HEADERS).status_code,409)
        with self.app.state.session_factory() as db:
            item=db.get(GuestInterview,identifier);state=guest.state_of(item)
            state["turn_deadline"]=(utcnow()-timedelta(seconds=1)).isoformat()
            guest.save_state(db,item,state,guest.review_deadline(state))
        skipped=self.client.post(api+"/skip",json={"index":1},headers=WRITE_HEADERS)
        self.assertEqual(skipped.status_code,200,skipped.text);self.assertEqual(skipped.json()["answered"],2)
        with self.app.state.session_factory() as db:
            state=guest.state_of(db.get(GuestInterview,identifier))
            self.assertEqual(state["answers"][1]["text"],"")
            self.assertTrue(state["answers"][1]["skipped"])
            self.assertIsNone(state["answers"][1]["coverage"])
            self.assertEqual(state["answers"][0]["capture"],"voice")
