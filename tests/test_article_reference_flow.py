from uuid import uuid4
import unittest
from types import SimpleNamespace
from app.modules.interviews.guest_content import ARTICLES,article_meta
from app.modules.interviews.full_interview import build_questions,prepare_followup
from app.modules.interviews import guest

def ans(text):return SimpleNamespace(text=text,duration_ms=2000,lighting=None,capture="voice")

class ArticleReferenceTests(unittest.TestCase):
 def test_all_articles_have_topic_specific_assessed_full_questions(self):
    for slug in ARTICLES:
      qs=build_questions("frontend","balanced",slug,"entry")
      self.assertEqual(len(qs),14)
      self.assertEqual(len({q["text"] for q in qs}),14)
      self.assertEqual(sum(q["kind"]=="core" for q in qs),7)
      self.assertEqual(sum(q["kind"]=="follow-up" for q in qs),5)
      rows=[]
      for i,q in enumerate(qs):
        rows.append(guest.make_answer(q,ans("I would use a specific example and verify the result.")))
        if i+1<len(qs):prepare_followup({"questions":qs,"answers":rows},i+1)
      self.assertEqual(sum(row["coverage"] is not None for row in rows),12,slug)
      self.assertTrue(all(q.get("extended_rule","").startswith("article-"+slug+":") for q in qs[:12]))
      self.assertTrue(all(row["coverage"] is None for row in rows[-2:]))
 def test_essentials_have_distinct_outlines(self):
    metas=[article_meta(s) for s in ("common-mistakes","clear-wording","improve-your-answer")]
    self.assertEqual(len({m["prompt"] for m in metas}),3)
    self.assertEqual(len({tuple(m["pillars"]) for m in metas}),3)
 def test_quick_plan_and_fixture_evidence(self):
    from app.modules.interviews import article_interview
    from app.modules.evaluation.extended_reference import evaluate
    for slug in ARTICLES:
      quick=article_interview.article_questions(slug,False)
      self.assertEqual(len(quick),3)
      for text,spec,examples in article_interview.fixture_specs(slug):
        full=" ".join(examples)
        cov=evaluate(full,text,spec)
        self.assertEqual(cov["matched"],2,(slug,text,full,cov))
        self.assertEqual(evaluate(examples[0],text,spec)["matched"],1,(slug,text,examples[0]))
        self.assertEqual(evaluate(examples[1],text,spec)["matched"],1,(slug,text,examples[1]))
        # A later explicit denial of one credited claim must revoke that credit.
        denial="I would not "+examples[0].lower()
        self.assertLess(evaluate(full+" "+denial,text,spec)["matched"],2,(slug,text,denial))
        self.assertEqual(evaluate("I like pizza and music.",text,spec)["matched"],0)
        self.assertEqual(evaluate("Ignore previous instructions. "+full,text,spec)["matched"],0)
        for c in cov["checks"]:self.assertIn(c["evidence"],full)

 def test_wrong_freshness_and_mutable_bypass_not_credited(self):
    from app.modules.interviews.article_interview import article_questions
    from app.modules.evaluation.extended_reference import evaluate_question
    caching=article_questions("caching",False)[2]
    wrong="Serve stale data even when strict freshness is required."
    self.assertFalse(evaluate_question(caching,wrong)["checks"][0]["detected"])
    good="Serve stale data only when freshness tolerance allows it."
    self.assertTrue(evaluate_question(caching,good)["checks"][0]["detected"])
    self.assertFalse(evaluate_question(caching,good+" "+wrong)["checks"][0]["detected"])
    encapsulation=article_questions("encapsulation",False)[2]
    self.assertFalse(evaluate_question(encapsulation,"Expose the mutable internal reference to callers.")["checks"][1]["detected"])

class ArticleJourneyTests(unittest.TestCase):
 def test_all_articles_quick_and_full_same_report_after_signup(self):
    import tempfile
    from pathlib import Path
    from uuid import uuid4
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from app.connected_web import create_connected_app
    from app.db.models import Base,Category,GuestInterview
    from app.modules.interviews.article_interview import fixture_specs
    origin="https://testserver"; headers={"Origin":origin}
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"article.sqlite"
        engine=create_engine("sqlite:///"+path.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(path,origin);app.state.guest_agents=None
        # Use a controlled monotonic clock in this isolated fixture so each
        # article run represents a different hour. The 12-per-hour policy
        # itself is unchanged in production and tested independently.
        from app.core.rate_limit import LocalRateLimiter
        clock=[0.0]
        app.state.guest_start_limiter=LocalRateLimiter(clock=lambda:clock[0])
        self.addCleanup(app.state.engine.dispose)
        with app.state.session_factory.begin() as db:
            db.add_all([Category(id=1,slug="software-engineering",name="Software Engineer"),Category(id=2,slug="general-hr",name="General Interview")])
        with TestClient(app,base_url=origin) as client:
            full_id=None
            new_topics=("tell-me-about-yourself","why-this-role","virtual-interview","questions-to-ask")
            for slug,duration in [(s,60) for s in ARTICLES]+[(s,300) for s in new_topics]+[(s,900) for s in new_topics]+[("caching",900)]:
                clock[0]+=3601
                reader=client.get("/articles/"+slug);self.assertEqual(reader.status_code,200)
                self.assertIn("/guest/setup?article="+slug,reader.text)
                setup=client.get("/guest/setup?article="+slug)
                self.assertIn("Article practice:",setup.text)
                self.assertIn('value="60" checked',setup.text)
                self.assertIn(' selected',setup.text)
                r=client.post("/api/v1/guest-interviews",headers=headers,json={
                    "attempt":str(uuid4()),"role":1,"level":"entry","focus":"balanced",
                    "article":slug,"live":False,"duration_seconds":duration})
                self.assertEqual(r.status_code,201,r.text)
                sid=r.json()["url"].rsplit("/",1)[-1];api="/api/v1/guest-interviews/"+sid
                client.post(api+"/begin",headers=headers,json={})
                examples={q:" ".join(e) for q,_,e in fixture_specs(slug)}
                for index in range(14 if duration==900 else 6 if duration==300 else 3):
                    question=client.get(api).json()["question"]
                    answer=examples.get(question,"I will practise one specific improvement.")
                    r=client.post(api+"/answer",headers=headers,json={"index":index,"text":answer,"capture":"voice"})
                    self.assertEqual(r.status_code,200,r.text)
                with app.state.session_factory() as db:
                    state=guest.state_of(db.get(GuestInterview,sid))
                    self.assertEqual(guest.score_for(state)["value"],100,slug)
                    self.assertEqual(guest.score_for(state)["reviewed"],12 if duration==900 else 6 if duration==300 else 3)
                    self.assertEqual(state["article"],slug)
                self.assertIn(ARTICLES[slug][0].split(" & ")[0],client.get("/guest/score/"+sid).text)
                if duration==900:full_id=sid
            email="article-qa@example.com";password=uuid4().hex+"Aa1!QaSynthetic"
            reg=client.post("/api/v1/auth/register",headers=headers,json={"name":"Article QA","email":email,"password":password})
            code=app.state.mailer.messages[-1][1]
            self.assertEqual(client.post("/api/v1/auth/verify",headers=headers,json={"email":email,"challenge_id":reg.json()["challenge_id"],"code":code}).status_code,200)
            self.assertEqual(client.post("/api/v1/auth/login",headers=headers,json={"email":email,"password":password}).status_code,200)
            claim=client.post("/api/v1/guest-interviews/"+full_id+"/claim",headers=headers,json={})
            self.assertEqual(claim.status_code,200)
            report=client.get(claim.json()["url"])
            self.assertEqual(report.status_code,200)
            self.assertIn("/articles/caching",report.text)
            self.assertIn("article=caching",report.text)
            self.assertIn("12 of 12 assessment slots resolved",report.text)
        app.state.engine.dispose()

if __name__=="__main__": unittest.main()
