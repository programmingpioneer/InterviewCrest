"""Self-review of saved demo answers, never an automated score."""
from html import escape
import json
from app.modules.evaluation.reference import load_report
from pathlib import Path
from fastapi.responses import HTMLResponse
from app.modules.learning.lessons import LESSONS
from .router import plan, transcript

def demo_review(db, session, role):
    saved=plan(session)
    topic=saved.get("topic")
    title=LESSONS[topic]["title"] if topic else saved.get("role",role)
    mode="Topic" if topic else "Role"
    turns=transcript(db,session.id)
    answers=[turn for turn in turns if turn["speaker"]=="candidate"]
    cards=[]
    saved_turns=[]
    guide_links=[]
    for i,answer in enumerate(answers):
        key=topic or saved["sources"][i]
        guide=LESSONS[key]
        comparison = (f"<summary>Answer outline</summary><p>{escape(saved['outlines'][i])}</p>"
                      if topic and saved.get("outlines") else
                      f"<summary>Compare with the guide</summary><p>{escape(guide['concept'])}</p>"
                      f"<p>{escape(guide['example'])}</p>")
        cards.append(f"""<article class="review-turn auth-card">
        <p class="eyebrow">QUESTION {i+1} / {escape(guide['title'])}</p>
        <h2>{escape(turns[2*i]['content'])}</h2>
        <h3>Your answer</h3><p>{escape(answer['content'])}</p>
        <details>{comparison}<a href="/v2-static/public-guides/{escape(key)}.html">Review this topic</a></details>
        </article>""")
        saved_turns.append(f"<li><strong>{escape(turns[2*i]['content'])}</strong><p>{escape(answer['content'])}</p></li>")
        guide_link=f'<li><a href="/v2-static/public-guides/{escape(key)}.html">{escape(guide["title"])}</a></li>'
        if guide_link not in guide_links:
            guide_links.append(guide_link)
    levels={"student":"Student / Intern","entry":"Entry level","mid":"Mid-level","senior":"Senior"}
    retry="/topic-interview?topic="+topic if topic else "/role-interview?role="+str(session.category_id)
    template = Path(__file__).resolve().parents[2] / "templates" / "scripted-review.html"
    source = template.read_text(encoding="utf-8")
    report=load_report(db,session)
    source = (source.replace("{{BACKEND_REPORT}}",escape(json.dumps(report,ensure_ascii=False),quote=True))
              .replace("{{MODE}}", mode)
              .replace("{{TITLE}}", escape(title))
              .replace("{{TOPIC}}", escape(topic or ""))
              .replace("{{ROLE_ID}}", "" if topic else str(session.category_id))
              .replace("{{ANSWERED}}", str(len(answers)))
              .replace("{{LEVEL}}", escape(levels.get(session.level,session.level)))
              .replace("{{LANGUAGE}}", "English" if session.language == "en" else "Urdu")
              .replace("{{RETRY}}", escape(retry))
              .replace("{{GUIDES}}", "".join(guide_links))
              .replace("{{TRANSCRIPT}}", "".join(saved_turns))
              .replace("{{CARDS}}", "".join(cards)))
    return HTMLResponse(source, headers={"Cache-Control":"no-store"})
