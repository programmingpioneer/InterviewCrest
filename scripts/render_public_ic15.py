"""Adapt the owner-supplied IC-15 desktop and mobile HTML to every existing public guide."""
from pathlib import Path
from html import escape
from collections import defaultdict
import sys,os,shutil,re,copy
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.modules.learning.lessons import LESSONS,lesson
from app.modules.learning.practice import PRACTICE
from app.seo import metadata
from render_public_tracks import INFO,group,guide_title

D=Path.home()/'Downloads'
ref=ROOT/'design/public-ic15';ref.mkdir(parents=True,exist_ok=True)
for mode in ('desktop','mobile'):
 source=D/f'ic_15_topic_detail_study_guide_{mode}.html'
 if not (ref/f'{mode}.html').exists():shutil.copy2(source,ref/f'{mode}.html')
desktop=(ref/'desktop.html').read_text(encoding='utf8')
mobile=(ref/'mobile.html').read_text(encoding='utf8')
temp=Path(os.environ['TEMP'])/'ic-stitch-1221'
icons=temp/'node_modules/lucide-static/icons'
def dom(text):return BeautifulSoup(text,'html.parser')
def add(node,classes):node['class']=list(dict.fromkeys(node.get('class',[])+classes.split()))
def label(node,value):node.clear();node.append(value)
def inject(node,html):
 for child in list(dom(html).contents):node.append(child)
def replace(node,html):node.clear();inject(node,html)
def url(key):return '/v2-static/public-guides/'+key+'.html'
def iconize(node):
 for i in node.select('i[data-lucide]'):
  f=icons/(i['data-lucide']+'.svg')
  if not f.exists():i.decompose();continue
  svg=dom(f.read_text(encoding='utf8')).svg;svg['class']=i.get('class',[]);svg['aria-hidden']='true'
  if svg.get('class'):svg.attrs.pop('width',None);svg.attrs.pop('height',None)
  i.replace_with(svg)
def txt(s):return escape(str(s),quote=True)
def initial(key):
 row=LESSONS[key];title=guide_title(key);slug=key.split('/')[0];track=INFO[slug][0];chapter=group(key)
 track_url='/v2-static/public-tracks/'+slug+'.html';practice='/topic-interview?topic='+key
 keys=[k for k in LESSONS if k.startswith(slug+'/')];pos=keys.index(key)
 groups=defaultdict(list)
 for k in keys:groups[group(k)].append(k)
 source=dom(desktop);m=dom(mobile)
 # Use the public guide version of the exact original breadcrumb header and mobile header.
 header=source.body.find('header');add(header,'ic15-desktop-header');nav=header.nav
 for a,href,name in zip(nav.select('a'),['/learning-introduction',track_url,track_url],['Learning Hub',track,chapter]):
  a['href']=href;label(a,name)
 for n in nav.find_all(['span'],recursive=False):
  if 'Classes and objects' in n.get_text():label(n,title)
 # Some final breadcrumb spans are nested. Remove static reference title wherever it occurs.
 for n in nav.find_all(['span','strong']):
  if n.get_text(strip=True)=='Classes and objects':label(n,title)
 for a in header.select('a'):
  if 'Practice' in a.get_text():a['href']=practice
 add(header,'ic15-public-top')
 mobile_header=m.body.header;add(mobile_header,'ic15-mobile-header')
 a=mobile_header.select('a');a[0]['href']=track_url;a[0]['aria-label']='Back to course topics';a[-1]['href']=practice
 for n in mobile_header.select('span'):
  if n.get_text(strip=True)=='Classes and objects':label(n,title)
 for current_header in (header,mobile_header):
  for old in current_header.select('button[aria-label="Bookmark topic"]'):
   new=dom(f'<a href="/login?guide={key}" aria-label="Save topic" title="Save topic" data-public-bookmark-icon class="ic15-header-bookmark"></a>').a
   new['class']=old.get('class',[])+['ic15-header-bookmark']
   for child in list(old.contents):new.append(child)
   for svg in new.select('svg'):svg['class']=[c for c in svg.get('class',[]) if c!='fill-current']
   old.replace_with(new)
 mobile_dock=m.body.find('nav',recursive=False);add(mobile_dock,'ic15-mobile-dock');mobile_dock['aria-label']='Public website navigation'
 for a,href,name in zip(mobile_dock.select('a'),['/','/learning-introduction','/live-interview','/login'],['Home','Learn','Interviews','Sign in']):
  a['href']=href;label(a.span,name)
  if name=='Sign in':
   i=a.find('i')
   if i:i['data-lucide']='log-in'
 main=source.main;main['id']='main';add(main,'ic15-main')
 banner,grid=main.find_all(recursive=False);add(banner,'ic15-track-banner')
 block=banner.find_all('div',recursive=False)[0]
 details=block.find_all('div',recursive=False)[0]
 for n,value in zip(details.find_all(recursive=False),[track,f'Study guides and practice topics · {chapter}']):label(n,value)
 badges=banner.find_all('div',recursive=False)[1]
 for n,value in zip(badges.find_all('span',recursive=False),[f'{len(groups)} chapters',f'{pos+1} / {len(keys)} guides','3 interview questions']):
  # Preserve the original badge's icon.
  old=n.find(['i','svg']);n.clear()
  if old:n.append(old)
  n.append(' '+value)
 add(grid,'ic15-course-grid')
 side,content=grid.find_all(recursive=False)
 side['id']='public-guide-topics';add(side,'ic15-course-side')
 content['id']='public-lesson';add(content,'ic15-guide-article')
 side_top=side.find_all('div',recursive=False)[0]
 for n in side_top.find_all('span'):
  if '/' in n.get_text():label(n,f'{pos+1} / {len(keys)}')
 track_info=side.find_all('div',recursive=False)[1]
 for n in track_info.find_all(['span','a']):
  if n.get_text(strip=True)=='Software Engineering':label(n,track)
 search=side.find('input');search['placeholder']='Search course topics';search['aria-label']='Search course topics';search['data-ic15-search']=''
 links=[]
 for name,items in groups.items():
  li=''.join(f'<a class="ic15-course-topic" href="{url(k)}"'+(' aria-current="page"' if k==key else '')+f'>{txt(guide_title(k))}</a>' for k in items)
  links.append(f'<details class="ic15-course-chapter"'+(' open' if key in items else '')+f'><summary><span>{txt(name)}</span><small>{len(items)} guides</small></summary><div>{li}</div></details>')
 replace(side.nav,f'<a class="ic15-course-topic ic15-track-back" href="{track_url}">Category overview</a>'+''.join(links)+'<p data-ic15-empty hidden>No matching topics.</p>')
 side.nav['aria-label']='Course topics'
 # Responsive mobile tabs from the mobile source, wired to the single live article.
 tabs=m.main.find_all(recursive=False)[1];add(tabs,'ic15-mobile-tabs')
 tab_buttons=tabs.find_all('button');tab_buttons[0]['data-ic15-tab']='lesson';tab_buttons[0]['aria-controls']='public-lesson';tab_buttons[0]['aria-pressed']='true';tab_buttons[1]['data-ic15-tab']='topics';tab_buttons[1]['aria-controls']='public-guide-topics';tab_buttons[1]['aria-pressed']='false'
 grid.insert_before(tabs)
 hero,core,worked,questions,mistake,quick,voice,footer=content.find_all(recursive=False)
 add(hero,'ic15-guide-hero')
 label(hero.h1,title)
 label(hero.p,row['concept'].split('. ',1)[0].rstrip('.')+'.')
 for n in hero.select('span'):
  if n.get_text(strip=True)=='In Progress':label(n,'Public study guide')
 for b in hero.select('button'):
  t=b.get_text(' ',strip=True)
  if 'Share' in t:b['data-ic15-share']=''
  elif 'Mark Complete' in t:
   a=dom(f'<a class="public-guide-save" href="/login?guide={key}">Save topic</a>').a
   b.replace_with(a)
 # Core and worked-example sections use original layout geometry and real topic content.
 if key=='software-engineering/classes-and-objects':
  label(core.p,row['concept']);label(worked.p,row['example'])
  for b in worked.select('button'):
   t=b.get_text(' ',strip=True)
   if 'Copy' in t:b['data-ic15-copy']=''
   elif 'Run' in t:b.replace_with(dom('<span class="ic15-code-note">Expected output shown</span>').span)
  code=worked.find('code') or worked.find('pre')
  if code:
   # Preserve meaningful content but remove presentation line numbers from copyable code.
   if code.find('span'):pass
 else:
  actual=dom(lesson(key))
  orig=actual.select_one('#core-concept')
  keep=core.find_all(recursive=False)[0]
  core.clear();core.append(keep)
  if orig:
   for child in list(orig.find_all(recursive=False)):
    if child.name=='h2' or 'lesson-heading' in child.get('class',[]):continue
    core.append(copy.copy(child))
  else:inject(core,f'<p>{txt(row["concept"])}</p>')
  actual_work=actual.select_one('#worked-example');keep=worked.find_all(recursive=False)[0]
  worked.clear();worked.append(keep)
  if actual_work:
   for child in list(actual_work.find_all(recursive=False)):
    if child.name in ('h2','a') or 'lesson-heading' in child.get('class',[]):continue
    worked.append(copy.copy(child))
  else:inject(worked,f'<p>{txt(row["example"])}</p>')
  for b in worked.select('[data-copy-example]'):b.attrs.pop('hidden',None);b['data-ic15-copy']=''
 for a in worked.select('a'):
  if a.get_text(strip=True)=='Further reading':a['href']=row['source'];a['target']='_blank';a['rel']='noopener noreferrer'
 # Explicit actual question/outline content, no sample score or candidate-only control.
 head=questions.find_all(recursive=False)[0]
 questions.clear();questions.append(head)
 inject(questions,'<div class="ic15-question-list">'+''.join(f'<details class="ic15-question"><summary><span>{i+1}. {txt(q)}</span></summary><div><strong>Answer outline</strong><p>{txt(answer)}</p></div></details>' for i,(q,answer) in enumerate(PRACTICE[key]))+'</div>')
 label(mistake.p,row['mistake'])
 for a in mistake.select('a'):a['href']=track_url;label(a,'Explore track')
 label(quick.h2,row['prompt'])
 if key=='software-engineering/classes-and-objects':
  for i,b in enumerate(quick.select('button')):b['data-ic15-quick']=str(i)
  quick.select_one('p')['data-ic15-quick-status']=''
 else:
  children=quick.find_all(recursive=False)
  for c in children[2:]:c.decompose()
  inject(quick,'<p class="font-body text-body-sm text-light-on-surface-variant">Try explaining your answer aloud, then compare with the practice question outlines.</p><a class="ic15-text-link" href="#sample-questions">Review the answer outlines</a>')
 for a in quick.select('a'):a['href']='#sample-questions'
 label(voice.p,f'Practice three questions on {title}. Sign in only when you start.')
 voice.a['href']=practice
 links=footer.select('a')
 for a,i,default in [(links[0],pos-1,'Back to track'),(links[-1],pos+1,'All course topics')]:
  if 0<=i<len(keys):a['href']=url(keys[i]);label(a,('Previous: ' if i<pos else 'Next: ')+guide_title(keys[i]))
  else:a['href']=track_url;label(a,default)
 for n in (header,mobile_header,main,mobile_dock):iconize(n)
 head='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+txt(title)+' | InterviewCrest</title><link rel="stylesheet" href="/v2-static/stitch-fonts.css"><link rel="stylesheet" href="/v2-static/public-ic15/exports.css"><link rel="stylesheet" href="/v2-static/public-ic15/guide.css"><link rel="stylesheet" href="/v2-static/public-guide-access.css"></head>'
 description=f"Study {title} with a core concept, worked example, common mistakes and three interview practice questions."
 head=head.replace("</head>",metadata(url(key),title,description,article=True)+"</head>",1)
 return head+'<body class="candidate-v2 ic15-public-guide" data-learning-export="15-public"><a href="#main" class="ic15-skip">Skip to study guide</a>'+str(header)+str(mobile_header)+str(main)+str(mobile_dock)+'<script src="/v2-static/ic15-public-guide.js" defer></script><script src="/v2-static/public-guide-access.js" defer></script><script src="/v2-static/partial-navigation.js?v=1" defer></script></body></html>'

out=ROOT/'app/static/public-guides'
for key in LESSONS:
 p=out/(key+'.html');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(initial(key),encoding='utf8')
cfg=dom(desktop).select_one('#tailwind-config').get_text().split('if (typeof module',1)[0]
cfg=cfg[cfg.index('globalThis.tailwind.config = ')+len('globalThis.tailwind.config = '):].strip().rstrip(';')
dist=ROOT/'app/static/public-ic15';dist.mkdir(exist_ok=True)
(temp/'public-ic15.config.js').write_text('module.exports = '+cfg+';\nmodule.exports.content=["'+str(out).replace('\\','/')+'/**/*.html"];',encoding='utf8')
(temp/'public-ic15.input.css').write_text('@tailwind base;\n@tailwind components;\n@tailwind utilities;\n',encoding='utf8')
print('Rendered',len(LESSONS),'public IC-15 topic guides, with original mobile controls and desktop article layout.')
