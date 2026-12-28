from pathlib import Path
import os
from playwright.sync_api import sync_playwright,expect
base='http://localhost:8775'
q=Path(os.environ['TEMP'])/'InterviewCrest-full-qa-1222'
pwd=next(x.split(': ',1)[1] for x in (q/'preview.out').read_text(encoding='utf-16').splitlines() if x.startswith('DEMO PASSWORD: '))
topic='software-engineering/classes-and-objects'
guide='/v2-static/public-guides/'+topic+'.html'
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':1440,'height':900})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(base+guide)
 page.locator('a[href="/interview/setup?topic='+topic+'"]:visible').first.click()
 expect(page).to_have_url(base+'/login?topic='+topic)
 page.fill('#email','preview@example.com');page.fill('#password',pwd)
 page.locator('form button[type=submit]').click();expect(page).to_have_url(base+'/interview/setup?topic='+topic,timeout=10000)
 expect(page.locator('.topic-flow-header')).to_be_visible()
 expect(page.locator('.workspace-nav')).not_to_be_visible()
 expect(page.locator('.topic-flow-header a[href="'+guide+'"]')).to_have_count(2)
 for width in [1440,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),('topic setup',width)
 page.goto(base+'/interview/setup')
 expect(page.get_by_role('heading',name='Role-Based Interview',exact=True)).to_be_visible()
 expect(page.locator('.role-card').first).to_be_visible()
 page.set_viewport_size({'width':1440,'height':900})
 expect(page.locator('.workspace-nav')).to_be_visible()
 expect(page.locator('.topic-flow-header')).to_have_count(0)
 page.locator('.role-card').first.click()
 expect(page.locator('#setup-selection')).to_be_visible()
 for width in [1440,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),('role setup',width)
 page.goto(base+'/interview/results/23')
 expect(page.locator('.topic-flow-header')).to_be_visible()
 expect(page.locator('.ic-report-sidebar')).not_to_be_visible()
 expect(page.locator('[data-report-score]')).to_have_text('0/100')
 for width in [1440,1024,768,390,320]:
  page.set_viewport_size({'width':width,'height':900})
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),('topic report',width)
 page.set_viewport_size({'width':390,'height':844})
 page.evaluate('window.modeNavProof=1')
 page.locator('.topic-flow-header a[href="/interview/history?kind=topic"]').click()
 expect(page).to_have_url(base+'/interview/history?kind=topic')
 expect(page.locator('[data-ref-mode=mobile].ref-topic-history')).to_be_visible()
 assert page.locator('[data-ref-mode=mobile] .ref-candidate-record[data-kind=role]:visible').count()==0
 assert page.evaluate('window.modeNavProof===1')
 page.goto(base+'/interview/history?kind=role')
 expect(page.locator('.candidate-source')).to_be_attached()
 page.set_viewport_size({'width':1440,'height':900})
 assert page.locator('[data-ref-mode=desktop] .ref-candidate-record[data-kind=topic]:visible').count()==0
 assert page.locator('[data-ref-mode=desktop] .ref-candidate-record[data-kind=role]:visible').count()>0
 role_report=page.locator('[data-ref-mode=desktop] .ref-candidate-record[data-kind=role] a[href^="/interview/results/"]:visible')
 if role_report.count():
  role_report.first.click()
  expect(page.locator('.demo-review[data-role-id]:not([data-role-id=""])')).to_be_visible()
  expect(page.locator('.ic-report-sidebar')).to_be_visible()
  expect(page.locator('.topic-flow-header')).to_have_count(0)
 page.goto(base+'/interview/room/23')
 expect(page.get_by_role('link',name='View Topic Report')).to_be_visible(timeout=10000)
 expect(page.locator('#leave-studio')).to_have_attribute('href',guide)
 assert not errors,errors
 print('PASS topic public setup/report, role workspace and history, mode-specific links and 15 responsive checks',flush=True)
 b.close()
