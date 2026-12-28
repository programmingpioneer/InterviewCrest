from playwright.sync_api import sync_playwright,expect
from pathlib import Path
from uuid import uuid4
import tempfile,json
BASE='http://localhost:8777'; H={'Origin':BASE}
out=Path(tempfile.mkdtemp(prefix='ic-new-seven-qa-'));print('QA_DIR',out,flush=True)
sizes=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600)]
errors=[];fail=[];count=0
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 c=b.new_context(viewport={'width':1366,'height':768},reduced_motion='reduce')
 p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)[:180]))
 p.on('response',lambda r:errors.append(f'{r.status} static {r.url.split("?")[0]}') if r.status>=400 and '/v2-static/' in r.url else None)
 def api(route,data):
  r=c.request.post(BASE+route,headers=H,data=data);assert r.ok,(route,r.status,r.text()[:100]);return r.json()
 def layout(name):
  global count
  for w,h in sizes:
   p.set_viewport_size({'width':w,'height':h});p.evaluate('document.fonts.ready');p.evaluate('scrollTo(0,0)')
   bad=p.evaluate("""()=>({overflow:document.documentElement.scrollWidth-innerWidth,clipped:[...document.querySelectorAll('main button,main input,main select,main a,.ic-setup button,.ic-score a,.ic-landing a')].filter(e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&e.type!=='hidden').filter(e=>{const r=e.getBoundingClientRect();return r.left<-2||r.right>innerWidth+2}).map(e=>e.id||e.textContent.trim().slice(0,35))})""")
   if bad['overflow']>1 or bad['clipped']:fail.append((name,w,h,bad))
   if w in (390,1366):p.screenshot(path=out/f'{name}-{w}.png',full_page=True,animations='disabled')
   count+=1
  p.set_viewport_size({'width':1366,'height':768})
  print('Checked',name,flush=True)
 p.goto(BASE+'/');layout('home')
 p.goto(BASE+'/guest/setup');layout('configure')
 role=int(p.locator('#guest-role option').evaluate_all("opts=>opts.find(o=>o.textContent.trim()==='Data Analyst').value"))
 data=api('/api/v1/guest-interviews',{'attempt':str(uuid4()),'role':role,'level':'entry','focus':'balanced','article':'','live':False,'duration_seconds':60})
 sid=data['url'].rsplit('/',1)[-1]; endpoint='/api/v1/guest-interviews/'+sid
 p.goto(BASE+data['url']);layout('room')
 api(endpoint+'/begin',{})
 for j,t in enumerate(['COUNT(*) counts all rows. COUNT(score) counts only non-null scores.','A LEFT JOIN keeps candidates without interviews. Count matching IDs.','Check missing scores and compare assumptions before using a mean.']):api(endpoint+'/answer',{'index':j,'text':t,'capture':'voice'})
 p.goto(BASE+'/guest/score/'+sid);layout('score')
 print('SCORE',p.locator('#guest-score').count(),'report link',p.locator('a[href*="/register"]:visible').count(),flush=True)
 p.locator('#tab-original').click();expect(p.locator('#panel-original')).to_be_visible()
 reg=p.locator('a[href*="/register"]:visible').first
 reg.click();p.wait_for_url('**/register*');layout('signup')
 email='stitch-qa-'+uuid4().hex[:10]+'@example.com';pwd='QA-'+uuid4().hex+'!'
 f=p.locator('#connected-register');f.locator('[name=name]').fill('Stitch QA');f.locator('[name=email]').fill(email);f.locator('[name=password]').fill(pwd);f.locator('#agree-terms').check();f.locator('button[type=submit]').click()
 p.wait_for_url('**/verify-email*');layout('otp')
 p.locator('#connected-verify button[type=submit]').click();p.wait_for_url('**/login*');layout('login')
 f=p.locator('#connected-login');f.locator('input[type=email]').fill(email);f.locator('input[type=password]').fill(pwd);f.locator('button[type=submit]').click();p.wait_for_url('**/guest/report/'+sid)
 expect(p.locator('[data-report-question]')).to_have_count(3)
 print('PASS same interview report after signup, verification and login',flush=True)
 b.close()
print('CHECKS',count,'FAIL',json.dumps(fail),'ERRORS',json.dumps(errors),flush=True)
assert not fail and not errors
