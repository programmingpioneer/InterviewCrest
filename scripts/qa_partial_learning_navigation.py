from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect
base='http://localhost:8775'
q=Path(os.environ['TEMP'])/'InterviewCrest-full-qa-1222'
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':390,'height':844})
 page.on('console',lambda m:print(m.text,flush=True) if 'Content navigation fallback' in m.text else None)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 def follow(path):
  link=page.locator('a[href="'+path+'"]:visible').first
  link.click(timeout=5000)
  expect(page).to_have_url(base+path)
  page.wait_for_function("!document.documentElement.classList.contains('ic-loading')")
  assert page.evaluate("window.navProof===321"),path
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),path
  print('partial',path,flush=True)
 page.goto(base+'/learning-introduction');page.evaluate('window.navProof=321')
 follow('/v2-static/public-tracks/software-engineering.html')
 follow('/v2-static/public-guides/software-engineering/encapsulation.html')
 page.go_back();expect(page).to_have_url(base+'/v2-static/public-tracks/software-engineering.html')
 page.wait_for_function("!document.documentElement.classList.contains('ic-loading')")
 assert page.evaluate("window.navProof===321")
 pwd=next(x.split(': ',1)[1] for x in (q/'preview.out').read_text(encoding='utf-16').splitlines() if x.startswith('DEMO PASSWORD: '))
 page.goto(base+'/login');page.fill('#email','preview@example.com');page.fill('#password',pwd)
 page.locator('form button[type=submit]').click();page.wait_for_url('**/dashboard')
 expect(page.locator('.candidate-source')).to_be_attached();page.evaluate('window.navProof=321')
 follow('/learning-hub')
 # A browser link from current authenticated dashboard to Hub uses normal server markup.
 expect(page.locator('main:visible')).to_be_visible()
 page.go_back();expect(page).to_have_url(base+'/dashboard')
 expect(page.locator('.candidate-source')).to_be_attached()
 assert page.evaluate('window.navProof===321')
 page.set_viewport_size({'width':1440,'height':900})
 follow('/interview/history')
 target=page.locator('[data-ref-mode=desktop] a[href^="/interview/results/"]:visible').first.get_attribute('href')
 follow(target)
 expect(page.get_by_role('heading',name='Automatic answer check').first).to_be_visible()
 page.go_back();expect(page).to_have_url(base+'/interview/history')
 expect(page.locator('.candidate-source')).to_be_attached()
 assert page.evaluate('window.navProof===321')
 print('errors',errors,flush=True); assert not errors
 b.close()
