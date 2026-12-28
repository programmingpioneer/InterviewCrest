"""Adapt the supplied IC-17 desktop source; mobile ordering uses the supplied mobile design."""
from pathlib import Path
from bs4 import BeautifulSoup

root=Path(__file__).resolve().parents[1]
d=BeautifulSoup((root/"design/topic-setup/desktop.html").read_text(encoding="utf8"),"html.parser")
m=BeautifulSoup((root/"design/topic-setup/mobile.html").read_text(encoding="utf8"),"html.parser")
assert m.main and d.main and d.select_one("#category-select")
overview,options,history=d.select("main > div > section")
device=d.select_one("main > aside > section")
overview["class"] += ["topic-setup-card","topic-overview"]
overview.select_one("#topic-title").string="{{TITLE}}"
overview.select_one("span[data-design-text-token=mono-sm]").string="TOPIC INTERVIEW · {{TRACK_NAME}}"
overview.select_one('a[href="#topic-detail"]')["href"]="{{GUIDE}}"
overview.select_one("#category-select").clear()
overview.select_one("#category-select").append("{{TRACK_OPTIONS}}")
overview.select_one("#topic-select").clear()
overview.select_one("#topic-select").append("{{TOPIC_OPTIONS}}")
progress=overview.select_one("div.rounded-md.bg-light-surface-alt")
progress["class"] += ["topic-readiness"]
progress.clear()
progress.append(BeautifulSoup('''<div class="topic-readiness-title"><strong>Topic Readiness &amp; Progress</strong><span>Study guide available</span></div>
<div class="topic-metrics"><div><small>Best reference score</small><strong>{{BEST}}</strong></div><div><small>Attempts</small><strong>{{ATTEMPTS}}</strong></div><div><small>Target coverage</small><strong>85%+</strong></div></div>
<div class="topic-coverage"><span>Track practice coverage ({{TRACK_DONE}} of {{TRACK_TOTAL}} topics)</span><strong>{{TRACK_PCT}}%</strong></div>
<progress value="{{TRACK_DONE}}" max="{{TRACK_TOTAL}}" aria-label="Track practice coverage"></progress>''',"html.parser"))
options["class"] += ["topic-setup-card","topic-options"]
group=options.select_one("#level-group")
group.clear()
for key,label in (("student","Student / Intern"),("entry","Entry level"),("mid","Mid-level"),("senior","Senior")):
 group.append(BeautifulSoup(f'<label class="topic-level"><input type="radio" name="level" value="{key}" {"checked" if key=="student" else ""}><span>{label}</span></label>',"html.parser"))
persona=options.select_one("#persona-group")
persona.replace_with(BeautifulSoup('''<div class="topic-interviewer"><img src="/v2-static/stitch-interviewer.webp" alt="" width="44" height="44"><div><strong>Local interviewer</strong><small>English voice · select in Audio settings</small></div><span class="topic-selected">Selected</span></div><input type="hidden" id="mode" name="mode" value="fallback">''',"html.parser"))
history["class"] += ["topic-setup-card","topic-history"]
history.select_one('a[href="#history"]')["href"]="/topic-interview/history"
history.select_one("div.divide-y").clear()
history.select_one("div.divide-y").append("{{HISTORY}}")
# Working device controls are the same preflight used by the existing role setup.
heading=device.find("div",recursive=False)
summary=device.select_one("#summary-topic").parent.parent
summary.select_one("#summary-topic").string="{{TITLE}}"
summary.select_one("#summary-persona").string="Local interviewer"
current=BeautifulSoup((root/"app/templates/practice-setup.html").read_text(encoding="utf8"),"html.parser")
audio=current.select_one("#setup-audio-settings")
device.clear()
device["class"] += ["topic-device-card"]
device.append(heading)
device.append(BeautifulSoup('<div id="preflight">{{CHECKS}}</div>',"html.parser"))
device.append(audio)
device.append(summary)
device.append(BeautifulSoup('''<div class="ic-begin topic-start"><div id="setup-selection" hidden></div><p id="setup-status" role="status">Loading practice options…</p><button form="setup-form" class="topic-start-button" type="submit" disabled>Start topic interview</button></div>''',"html.parser"))
# Use local icon sprite for surviving exported icons; no remote JS or asset dependencies.
for elm in (overview,options,history,device):
 for icon in elm.select("i[data-lucide]"):
  name=icon["data-lucide"]
  icon.replace_with(BeautifulSoup(f'<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><use href="/v2-static/interface-icons.svg#{name}"></use></svg>',"html.parser"))
out='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><title>{{TITLE}} · Topic Interview | InterviewCrest</title>
<link rel="stylesheet" href="/v2-static/stitch-fonts.css"><link rel="stylesheet" href="/v2-static/report-stitch/exports.css"><link rel="stylesheet" href="/v2-static/preflight.css"><link rel="stylesheet" href="/v2-static/topic-setup.css?v=ic17-1"></head>
<body class="ic-topic-setup"><a class="topic-skip" href="#main">Skip to content</a>
<header class="topic-setup-header"><a class="topic-brand" href="/">InterviewCrest</a><nav aria-label="Topic navigation"><a href="/learning-introduction">Learning Hub</a><span>/</span><a href="{{GUIDE}}">Study guide</a><span>/</span><strong>Topic Interview</strong></nav><div class="topic-header-actions"><span>Topic Workspace</span><a href="/topic-interview/progress">Progress</a><a href="/topic-interview/history">My Topic Reports</a></div></header>
<main id="main" class="topic-setup-main"><form id="setup-form" data-topic-setup="true" data-topic="{{TOPIC}}"><fieldset id="role" hidden><div id="role-cards"></div></fieldset>'''
out+=str(overview)+str(options)+str(history)+str(device)
out+='''</form></main><nav class="topic-setup-dock" aria-label="Mobile navigation"><a href="/">Home</a><a href="/learning-introduction">Learn</a><a href="/topic-interview" aria-current="page">Interview</a><a href="/topic-interview/history">Reports</a></nav>
<script src="/v2-static/topic-setup.js" defer></script><script src="/v2-static/connected-setup.js?v=ic17-1" defer></script></body></html>'''
(root/"app/templates/topic-setup.html").write_text(out,encoding="utf8")
