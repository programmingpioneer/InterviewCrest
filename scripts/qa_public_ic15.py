from pathlib import Path
import os
from playwright.sync_api import sync_playwright,expect
base='http://localhost:8775'
q=Path(os.environ['TEMP'])/'InterviewCrest-full-qa-1222'
guides=sorted(Path('app/static/public-guides').rglob('*.html'))
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge',headless=True)
 page=b.new_page(viewport={'width':1440,'height':900})
 errors=[];externals=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('request',lambda r:externals.append(r.url) if not r.url.startswith(base) else None)
 for f in guides:
  path='/v2-static/public-guides/'+f.relative_to('app/static/public-guides').as_posix()
  page.goto(base+path)
  expect(page.locator('[data-learning-export="15-public"]')).to_be_attached()
  expect(page.locator('.ic15-question')).to_have_count(3)
  assert page.locator('.workspace-nav,.candidate-source').count()==0
  for width in (1440,390):
   page.set_viewport_size({'width':width,'height':900})
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(path,width,page.evaluate('document.documentElement.scrollWidth'))
   expect(page.locator('#public-lesson')).to_be_visible()
  print(path,'PASS',flush=True)
 # The actual public Hub path and exact desktop/mobile reference guide.
 page.set_viewport_size({'width':1440,'height':900})
 page.goto(base+'/learning-introduction')
 page.evaluate('window.ic15Proof=1')
 page.locator('a[href="/v2-static/public-tracks/software-engineering.html"]:visible').first.click()
 expect(page).to_have_url(base+'/v2-static/public-tracks/software-engineering.html')
 page.locator('a[href="/v2-static/public-guides/software-engineering/classes-and-objects.html"]:visible').first.click()
 expect(page).to_have_url(base+'/v2-static/public-guides/software-engineering/classes-and-objects.html')
 expect(page.get_by_role('heading',name='Classes and objects',exact=True)).to_be_visible()
 assert page.evaluate('window.ic15Proof===1')
 page.wait_for_function('!document.documentElement.classList.contains("ic-loading")')
 page.screenshot(path=str(q/'public-ic15-desktop.png'),full_page=True)
 page.set_viewport_size({'width':390,'height':844})
 page.screenshot(path=str(q/'public-ic15-mobile.png'),full_page=True)
 page.get_by_role('button',name='Course Topics').click()
 expect(page.locator('#public-guide-topics')).to_be_visible()
 page.locator('input[data-ic15-search]').fill('encapsulation')
 page.locator('#public-guide-topics a[href="/v2-static/public-guides/software-engineering/encapsulation.html"]').click()
 expect(page).to_have_url(base+'/v2-static/public-guides/software-engineering/encapsulation.html')
 expect(page.locator('#public-lesson')).to_be_visible()
 assert page.evaluate('window.ic15Proof===1')
 page.locator('a[href="/interview/setup?topic=software-engineering/encapsulation"]:visible').first.click()
 expect(page).to_have_url(base+'/login?topic=software-engineering/encapsulation')
 assert not errors,errors
 assert not externals,externals
 print('PASS all 24 guide pairs, public links, mobile search/tabs and auth gate',flush=True)
 b.close()
