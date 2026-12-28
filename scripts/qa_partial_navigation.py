"""Read-only navigation QA against the existing disposable local preview."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect
base='http://localhost:8775'
q=Path(os.environ['TEMP'])/'InterviewCrest-full-qa-1222'
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':1440,'height':900})
 errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(base+'/')
 page.evaluate("window.navProof=123;window.originalHeader=document.querySelector('body > header')")
 page.locator('#public-nav a[href="/features"]').click()
 expect(page).to_have_url(base+'/features')
 assert page.evaluate('window.navProof===123 && originalHeader===document.querySelector("body > header")'), 'Public link fully reloaded the document'
 page.locator('#public-nav a[href="/learning-introduction"]').click()
 expect(page).to_have_url(base+'/learning-introduction')
 expect(page.locator('#public-hub-search')).to_be_visible()
 page.locator('#public-hub-search').fill('software')
 expect(page.locator('[data-public-search-count]')).to_contain_text('matching')
 page.go_back();expect(page).to_have_url(base+'/features')
 assert page.evaluate('window.navProof===123')
 page.go_forward();expect(page).to_have_url(base+'/learning-introduction')
 assert page.evaluate('window.navProof===123')
 pwd=next(x.split(': ',1)[1] for x in (q/'preview.out').read_text(encoding='utf-16').splitlines() if x.startswith('DEMO PASSWORD: '))
 page.goto(base+'/login');page.fill('#email','preview@example.com');page.fill('#password',pwd)
 page.locator('form button[type=submit]').click();page.wait_for_url('**/dashboard')
 expect(page.locator('.candidate-source')).to_be_attached()
 page.evaluate("window.navProof=456;window.originalSidebar=document.querySelector('[data-ref-mode=desktop] aside')")
 for path in ('/settings','/profile','/interview/history','/dashboard'):
  page.locator('[data-ref-mode=desktop] a:visible[href="'+path+'"]').first.click()
  expect(page).to_have_url(base+path)
  assert page.evaluate('window.navProof===456 && originalSidebar===document.querySelector("[data-ref-mode=desktop] aside")'), 'Candidate link fully reloaded the document'
  expect(page.locator('[data-ref-mode=desktop] [data-ref-main]')).to_be_visible()
  if path=='/interview/history':
   search=page.locator('[data-ref-mode=desktop] input[type=search]')
   search.fill('doesnotexist123')
   expect(page.locator('[data-ref-mode=desktop]').get_by_text('No matching interviews.')).to_be_visible()
  if path=='/profile': expect(page.locator('[data-ref-mode=desktop] select[name=role]')).to_be_enabled()
 page.set_viewport_size({'width':390,'height':844})
 page.locator('[data-ref-mode=mobile] a:visible[href="/learning-hub"]').first.click()
 expect(page).to_have_url(base+'/learning-hub')
 page.wait_for_function("!document.documentElement.classList.contains('ic-loading')")
 assert page.evaluate('window.navProof===456'), 'Learning workspace reloaded'
 page.go_back()
 expect(page).to_have_url(base+'/dashboard')
 expect(page.locator('.candidate-source')).to_be_attached()
 assert page.evaluate('window.navProof===456'), 'Back to Dashboard reloaded'
 page.set_viewport_size({'width':1440,'height':900})
 page.locator('[data-ref-mode=desktop] a:visible[href="/interview/history"]').first.click()
 expect(page).to_have_url(base+'/interview/history')
 report=page.locator('[data-ref-mode=desktop] a:visible[href^="/interview/results/"]').first
 report_path=report.get_attribute('href')
 report.click(timeout=5000)
 expect(page).to_have_url(base+report_path)
 page.wait_for_function("!document.documentElement.classList.contains('ic-loading')")
 assert page.evaluate('window.navProof===456'), 'Report reloaded'
 expect(page.get_by_role('heading',name='Automatic answer check').first).to_be_visible()
 page.go_back();expect(page).to_have_url(base+'/interview/history')
 expect(page.locator('.candidate-source')).to_be_attached()
 assert page.evaluate('window.navProof===456'), 'History reloaded'
 assert not errors,errors
 print('PASS: public + candidate partial navigation, history, real data and controls')
 b.close()
