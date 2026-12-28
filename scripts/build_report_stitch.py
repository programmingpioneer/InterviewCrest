from pathlib import Path
from bs4 import BeautifulSoup
import os, re, shutil
current=Path("app/templates/scripted-review.html")
if current.exists() and "/v2-static/automatic-rubrics.js" in current.read_text(encoding="utf8"):
 raise SystemExit("Automatic report is already active. The original IC-19 import must not overwrite it.")
base=Path.home()/'Downloads'
desktop=base/'ic_19_post_interview_evaluation_report_desktop (3).html'
mobile=base/'ic_19_post_interview_evaluation_report_mobile (4).html'
refs=Path('design/report-stitch');refs.mkdir(parents=True,exist_ok=True)
for p,mode in [(desktop,'desktop'),(mobile,'mobile')]:shutil.copy2(p,refs/(mode+'.html'))
d=BeautifulSoup(desktop.read_text(encoding='utf8'),'html.parser')
m=BeautifulSoup(mobile.read_text(encoding='utf8'),'html.parser')
def frag(markup):return BeautifulSoup(markup,'html.parser')
def replace(node,markup):
 node.clear()
 for child in list(frag(markup).contents):node.append(child)
def add(node,classes):node['class']=list(dict.fromkeys(node.get('class',[])+classes.split()))
def text_node(node,msg):node.clear();node.append(msg)
sidebar=d.body.aside;add(sidebar,'ic-report-sidebar')
# Use original navigation, but only actual InterviewCrest destinations and no mock identity.
nav=sidebar.nav
links={'Dashboard':'/dashboard','Learning Hub':'/learning-hub','AI Interview':'/interview/setup','Interview History':'/interview/history','Saved Topics':'/saved-topics','Career & Resume':'/profile','Settings':'/settings'}
for a in nav.select('a'):
 label=' '.join(a.stripped_strings);a['href']=links.get(label,'/dashboard')
 if label=='Interview History':a['aria-current']='page'
 else:a.attrs.pop('aria-current',None)
identity=sidebar.find_all('div',recursive=False)[-1]
replace(identity,'<a href="/profile" class="inline-flex items-center gap-2 font-label text-label-md text-light-on-surface-variant"><i data-lucide="user-round" class="w-5 h-5"></i>Candidate workspace</a>')
sidebar.select_one('a')['href']='/'
desktop_header=d.body.find('header');add(desktop_header,'ic-report-desktop-header')
for a in desktop_header.select('a'):
 label=' '.join(a.stripped_strings)
 a['href']='{{RETRY}}' if 'Practice' in label else '/interview/history'
 if 'Practice' in label:text_node(a.find('span') or a,'Practice Again') if a.find('span') else None
for toast in desktop_header.select('#report-toast'):toast.decompose()
mobile_header=m.body.header;add(mobile_header,'ic-report-mobile-header')
mobile_header.select_one('a')['href']='/interview/history';mobile_header.select_one('a')['aria-label']='Back to interview history'
mobile_header.select('a')[-1]['href']='{{RETRY}}'
mobile_dock=m.body.find('nav',recursive=False);add(mobile_dock,'ic-report-mobile-dock')
for a,href in zip(mobile_dock.select('a'),['/dashboard','/learning-hub','/interview/setup','/profile']):a['href']=href
main=d.main;main['id']='main';add(main,'demo-review ic-report-main');main['data-topic']='{{TOPIC}}';main['data-role-id']='{{ROLE_ID}}';main['data-review-title']='{{TITLE}} practice report';main['data-answer-count']='{{ANSWERED}}'
hero,summary,charts,observations,grid=main.find_all(recursive=False)
add(hero,'ic-report-hero')
copy,metrics=hero.find_all('div',recursive=False)
labels=copy.find('div',recursive=False)
replace(labels,'<span class="font-mono text-mono-sm text-dark-primary">DIRECT SESSION RESULT <span data-report-id></span></span><span class="inline-flex items-center gap-1 px-gutter-sm py-0.5 rounded-full bg-navy-border text-navy-text font-label text-label-sm"><i data-lucide="check-circle" class="w-4 h-4"></i>Saved scripted practice</span>')
text_node(copy.h1,'{{TITLE}} — Evaluation Report');text_node(copy.p,'Review your saved {{MODE}} interview answers and compare them with the study guide. Self-review is not an automated AI grade.')
add(metrics,'ic-report-hero-metrics')
cards=metrics.find_all('div',recursive=False)
replace(cards[0],'<span class="font-label text-label-sm text-navy-muted">Self-review score</span><strong class="font-mono text-headline-md tabular-nums text-navy-text" data-report-score>—/100</strong><span class="font-label text-label-sm text-dark-primary" data-score-note>Not scored yet</span>')
replace(cards[1],'<span class="font-label text-label-sm text-navy-muted">Delivery metrics</span><strong class="font-mono text-headline-md text-navy-text">—</strong><span class="font-label text-label-sm text-navy-muted">Not measured</span>')
replace(cards[2],'<span class="font-label text-label-sm text-navy-muted">Self-review</span><strong class="font-mono text-title-lg text-navy-text" data-report-points>—</strong><span class="font-label text-label-sm text-navy-muted" data-report-count>Rate your answers</span>')
add(summary,'review-summary ic-report-summary');summary['aria-label']='Session details'
for card,(label,value) in zip(summary.find_all('article',recursive=False),[('Duration','Not recorded'),('Questions answered','{{ANSWERED}} / 3'),('Experience level','{{LEVEL}}'),('Language','{{LANGUAGE}}')]):
 replace(card,f'<span class="font-label text-label-sm text-light-on-surface-variant">{label}</span><strong class="font-title text-title-lg text-light-on-surface">{value}</strong>')
add(charts,'ic-report-charts');charts['aria-label']='Self-review charts'
a,b=charts.find_all('article',recursive=False)
replace(a,'''<div class="flex items-start justify-between gap-gutter-sm"><div><p class="font-mono text-mono-sm text-light-primary">COMPETENCY RADAR</p><h2 class="font-title text-title-md text-light-on-surface">Self-review skill profile</h2></div><span class="ic-report-badge">Self-assessed</span></div>
<div class="ic-radar-wrap"><svg viewBox="0 0 330 238" role="img" aria-label="Three skill criteria; chart displays saved self-review only" class="ic-report-radar"><g class="ic-radar-grid" fill="none" stroke="#e2e8f0" stroke-width="1.2"><polygon points="165,23 67,193 263,193"/><polygon points="165,51 91.5,178.75 238.5,178.75"/><polygon points="165,79 116,164.5 214,164.5"/><polygon points="165,107 140.5,150.25 189.5,150.25"/><path d="M165 135V23M165 135 67 193M165 135 263 193"/></g><polygon data-radar-polygon points="" fill="#2563eb" fill-opacity=".16" stroke="#2563eb" stroke-width="2.5" hidden=""/><g fill="#475569" font-size="11" font-family="Inter,sans-serif"><text x="165" y="14" text-anchor="middle">Technical accuracy</text><text x="62" y="215" text-anchor="middle">Concrete example</text><text x="268" y="215" text-anchor="middle">Depth &amp; trade-offs</text></g></svg></div><div class="ic-chart-values"><span>Accuracy <strong data-skill="0">—</strong></span><span>Examples <strong data-skill="1">—</strong></span><span>Depth <strong data-skill="2">—</strong></span></div><p class="ic-chart-note" data-chart-note>Save your self-review to display this chart.</p>''')
replace(b,'''<div class="flex items-start justify-between gap-gutter-sm"><div><p class="font-mono text-mono-sm text-light-primary">SESSION TIMELINE · QUESTION REVIEW</p><h2 class="font-title text-title-md text-light-on-surface">Question-by-question score</h2></div><span class="ic-report-badge">Self-review</span></div>
<div class="ic-timeline" aria-label="Self-review scores per question"><div class="ic-timeline-axis"><span>100%</span><span>75%</span><span>50%</span><span>0%</span></div><div class="ic-timeline-bars" data-timeline><div><span>Not scored</span></div></div></div><p class="ic-chart-note">Scores are calculated from your own 0–2 criterion ratings, not inferred from speech or video.</p>''')
add(observations,'ic-report-observations');observations['aria-label']='Interview delivery metrics'
# Preserve the reference's dark banner and metric-card structure, but never exhibit simulated psychological grades.
replace(observations,'''<div class="bg-premium-navy px-gutter-xl py-gutter-lg flex flex-wrap items-center justify-between gap-gutter-md border-b border-navy-border"><div><p class="font-mono text-mono-sm text-dark-primary">INTERVIEW DELIVERY · SESSION SIGNALS</p><h2 class="font-title text-title-lg text-navy-text">Voice &amp; behavioral metrics</h2></div><span class="ic-report-badge ic-report-badge-dark">Not measured</span></div><div class="ic-observation-body"><div class="ic-observation-grid"><article><i data-lucide="mic"></i><span>Speaking pace</span><strong>—</strong><small>Not recorded</small></article><article><i data-lucide="audio-lines"></i><span>Filler words</span><strong>—</strong><small>Not recorded</small></article><article><i data-lucide="clock"></i><span>Response latency</span><strong>—</strong><small>Not recorded</small></article><article><i data-lucide="video"></i><span>Camera signals</span><strong>—</strong><small>Not evaluated</small></article></div><div class="ic-observation-note"><i data-lucide="info"></i><div><strong>Delivery feedback is unavailable for this practice.</strong><p>InterviewCrest has saved your actual answers. This local scripted session does not measure or infer emotional state, eye contact or readiness.</p></div></div></div>''')
add(grid,'ic-review-grid ic-report-grid')
questions,side=grid.find_all(recursive=False)
add(questions,'review-questions');add(side,'review-side')
replace(questions,'''<div class="flex flex-wrap items-center justify-between gap-gutter-sm"><div><h2 class="font-title text-title-lg text-light-on-surface">Question-by-question evaluation</h2><p class="font-body text-body-sm text-light-on-surface-variant">Compare each submitted answer with its outline.</p></div><span class="ic-report-badge" data-report-calibrated>Not rated</span></div>{{CARDS}}<details class="auth-card review-transcript"><summary>Saved live transcript</summary><ol>{{TRANSCRIPT}}</ol></details>''')
replace(side,'''<section class="auth-card review-focus"><h2 class="font-title text-title-md">Self-review checklist</h2><p>Compare your answer, example and trade-offs with the outline.</p></section><div class="review-next"><section class="auth-card ic-report-guide"><p class="font-mono text-mono-sm text-light-primary">RECOMMENDED STUDY GUIDES</p><h2 class="font-title text-title-md">Continue learning</h2><ul>{{GUIDES}}</ul></section><section class="auth-card ic-report-retry"><h2 class="font-title text-title-md">Save &amp; next steps</h2><p>Save your self-review in this browser or start another practice.</p><a class="button secondary" href="{{RETRY}}">Practice again</a><a class="practice-progress-link" href="/interview/history">Back to Interview History</a></section></div>''')
# Inline existing Lucide icons, no network runtime.
cfg=d.select_one('#tailwind-config').get_text()
cfg=cfg.split("if (typeof module",1)[0];cfg=cfg[cfg.index('globalThis.tailwind.config = ')+len('globalThis.tailwind.config = '):].strip().rstrip(';')
temp=Path(os.environ['TEMP'])/'ic-stitch-1221'
icons=temp/'node_modules/lucide-static/icons'
def iconize(node):
 for i in node.select('i[data-lucide]'):
  name=i['data-lucide'];path=icons/(name+'.svg')
  if not path.exists():i.decompose();continue
  sv=frag(path.read_text(encoding='utf8')).svg
  sv['class']=i.get('class',[]);sv['aria-hidden']='true';sv.attrs.pop('width',None);sv.attrs.pop('height',None)
  i.replace_with(sv)
for n in (sidebar,desktop_header,mobile_header,main,mobile_dock):iconize(n)
head='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Evaluation report | InterviewCrest</title><link rel="stylesheet" href="/v2-static/stitch-fonts.css"><link rel="stylesheet" href="/v2-static/report-stitch/exports.css"><link rel="stylesheet" href="/v2-static/practice-progress.css?v=report-ui-3"><link rel="stylesheet" href="/v2-static/report-stitch/report.css"></head>'''
out=head+'<body class="candidate-v2 workspace ic-report-reference"><a href="#main" class="ic-report-skip">Skip to report</a>'+str(sidebar)+'<div class="ic-report-page">'+str(desktop_header)+str(mobile_header)+str(main)+str(mobile_dock)+'</div><script src="/v2-static/practice-progress.js?v=report-ui-3" defer></script><script src="/v2-static/partial-navigation.js?v=1" defer></script></body></html>'
p=Path('app/templates/scripted-review.html');p.write_text(out,encoding='utf8')
dist=Path('app/static/report-stitch');dist.mkdir(exist_ok=True)
(temp/'report-stitch.config.js').write_text('module.exports = '+cfg+';\nmodule.exports.content=["'+str(Path.cwd()/p).replace('\\','/')+'"];',encoding='utf8')
(temp/'report-stitch.input.css').write_text('@tailwind base;\n@tailwind components;\n@tailwind utilities;\n',encoding='utf8')
print('Original desktop/mobile shell adapted; no sample metrics or answers imported.')
