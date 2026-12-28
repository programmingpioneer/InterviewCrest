from pathlib import Path
import os
from playwright.sync_api import sync_playwright,expect
base=os.environ.get('IC_QA_BASE','http://localhost:8776');q=Path(os.environ['TEMP'])/'InterviewCrest-full-qa-1222'
pwd=next(x.split(': ',1)[1] for x in (q/'preview.out').read_text(encoding='utf-16').splitlines() if x.startswith('DEMO PASSWORD: '))
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':1440,'height':900})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(base+'/')
 topic=page.locator('[data-interview-path=topic] .landing-path-cta')
 role=page.locator('[data-interview-path=role] .landing-path-cta')
 expect(topic).to_have_attribute('href','/topic-interview')
 expect(role).to_have_attribute('href','/role-interview')
 assert page.locator('[data-interview-path=topic] a[href^="/v2-static/public-guides/"]').count()==3
 topic.click();expect(page).to_have_url(base+'/login?view=topic')
 page.goto(base+'/learning-introduction')
 page.locator('a[href="/v2-static/public-tracks/data-science-ai.html"]:visible').first.click()
 page.locator('a[href="/v2-static/public-guides/data-science-ai/joins.html"]:visible').first.click()
 expect(page.locator('a[href="/topic-interview?topic=data-science-ai/joins"]:visible').first).to_be_visible()
 for path in ['/features','/how-it-works','/live-interview','/about','/learning-introduction']:
  page.goto(base+path)
  body=page.locator('body').inner_text().lower()
  assert 'role-based interview' not in body and 'role interview' not in body,(path,body)
  assert page.locator('main a[href="/dashboard"]').count()==0,path
 page.goto(base+'/');page.locator('[data-interview-path=role] .landing-path-cta').click()
 expect(page).to_have_url(base+'/login?view=role')
 page.fill('#email','preview@example.com');page.fill('#password',pwd)
 page.locator('form button[type=submit]').click();expect(page).to_have_url(base+'/role-interview',timeout=10000)
 expect(page.locator('.role-card').first).to_be_visible()
 card=page.locator('.role-card').filter(has_text='Data Analyst').first
 card.click()
 expect(page.locator('#role-preparation')).to_be_visible()
 expect(page.locator('.role-prep-card')).to_have_count(3)
 assert page.locator('.role-prep-card a[href^="/v2-static/public-guides/"]').count()==3
 for width in [1440,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),('setup',width)
 page.goto(base+'/role-interview/dashboard')
 expect(page.locator('.candidate-source')).to_be_attached(timeout=10000)
 for width,mode in [(1440,'desktop'),(390,'mobile')]:
  page.set_viewport_size({'width':width,'height':900})
  view=page.locator('[data-ref-mode='+mode+']')
  expect(view).to_be_visible()
  body=view.inner_text().lower()
  for old in ('learning hub','continue learning','study guides','saved topics','topic /','topic interview'):assert old not in body,(width,old)
  expect(view.get_by_text('Prepare Your Next Role',exact=True)).to_be_visible()
  assert view.locator('.ref-candidate-record[data-kind=topic]').count()==0
  assert view.locator('.ref-role-prep-list a[href^="/role-interview?role="]').count()>0
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
  page.screenshot(path=str(q/f'role-only-dashboard-{width}.png'),full_page=True)
 page.goto(base+'/role-interview/progress')
 expect(page.get_by_role('heading',name='Role Interview Progress').first).to_be_visible()
 expect(page.get_by_text('Recent Role Interview Results').first).to_be_visible(timeout=15000)
 assert not page.get_by_text('Study Progress',exact=True).is_visible()
 assert not page.get_by_text('Learning Hub',exact=True).is_visible()
 assert not errors,errors
 print('PASS landing links, topic-only public pages, role login return, preparation cards, role-only dashboard and progress',flush=True)
 b.close()
