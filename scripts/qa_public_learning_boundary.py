from pathlib import Path
import os
from playwright.sync_api import sync_playwright,expect
base='http://localhost:8775'
q=Path(os.environ['TEMP'])/'InterviewCrest-full-qa-1222'
pwd=next(x.split(': ',1)[1] for x in (q/'preview.out').read_text(encoding='utf-16').splitlines() if x.startswith('DEMO PASSWORD: '))
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':1440,'height':900})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def public(path):
  expect(page).to_have_url(base+path)
  assert page.locator('.candidate-source,.workspace-nav').count()==0,path
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),path
 page.goto(base+'/learning-hub');public('/learning-introduction')
 page.goto(base+'/learning-hub/data-science-ai');public('/v2-static/public-tracks/data-science-ai.html')
 page.goto(base+'/learning-hub/data-science-ai/joins');public('/v2-static/public-guides/data-science-ai/joins.html')
 practice=page.locator('a[href="/interview/setup?topic=data-science-ai/joins"]:visible').first
 expect(practice).to_be_visible()
 expect(page.locator('a[href="/login?guide=data-science-ai/joins"]:visible').first).to_be_visible()
 practice.click();expect(page).to_have_url(base+'/login?topic=data-science-ai/joins')
 print('PASS public Hub, legacy links, public guide and sign-in gate',flush=True)
 page.goto(base+'/login');page.fill('#email','preview@example.com');page.fill('#password',pwd)
 page.locator('form button[type=submit]').click();page.wait_for_url('**/dashboard',timeout=10000)
 expect(page.locator('.candidate-source')).to_be_attached()
 assert page.locator('[data-ref-mode=desktop] aside a[href="/learning-hub"],[data-ref-mode=desktop] aside a[href="/learning-introduction"]').count()==0
 page.set_viewport_size({'width':390,'height':844})
 expect(page.locator('[data-ref-mode=mobile] nav a[href="/my-progress"]:visible').first).to_be_visible()
 assert page.locator('[data-ref-mode=mobile] nav a[href="/learning-hub"]').count()==0
 page.set_viewport_size({'width':1440,'height':900})
 page.evaluate('window.publicBoundaryProof=1')
 page.locator('[data-ref-mode=desktop] a[href="/learning-introduction"]:visible').first.click()
 public('/learning-introduction')
 assert page.evaluate('window.publicBoundaryProof===1')
 page.locator('a[href="/v2-static/public-tracks/data-science-ai.html"]:visible').first.click()
 public('/v2-static/public-tracks/data-science-ai.html')
 page.locator('a[href="/v2-static/public-guides/data-science-ai/joins.html"]:visible').first.click()
 public('/v2-static/public-guides/data-science-ai/joins.html')
 save=page.locator('button[data-public-bookmark="data-science-ai/joins"]:visible').first
 expect(save).to_be_visible(timeout=10000)
 # Verify the existing bookmark endpoint is called without changing the user’s actual database.
 calls=[]
 def mock(route):
  calls.append(route.request.post_data_json);route.fulfill(status=200,content_type='application/json',body='{}')
 page.route('**/api/v1/learning-state/guides/data-science-ai/joins',mock)
 before=save.get_attribute('aria-pressed')
 save.click()
 expect(save).to_have_attribute('aria-pressed','false' if before=='true' else 'true')
 assert len(calls)==1
 page.unroute('**/api/v1/learning-state/guides/data-science-ai/joins',mock)
 page.goto(base+'/interview/results/23')
 expect(page.locator('[data-report-score]')).to_have_text('0/100')
 assert page.locator('.review-turn a[href^="/v2-static/public-guides/"]').count()==3
 print('PASS authenticated candidate navigation, public transition, bookmark control and auto report links',flush=True)
 assert not errors,errors
 b.close()
