
from scripts.qa_guest_devices import complete_device_checks
"""Isolated Edge voice-turn acceptance, using synthetic speech/device events only."""
from pathlib import Path
import os,sqlite3,json,time
from uuid import uuid4
from tests.test_guest_natural_backend import HTTP_ANSWER,RACE_ANSWER
from playwright.sync_api import sync_playwright,expect
BASE='http://localhost:8776'
FAKE="""window.SpeechRecognition=class{static async available(){return 'available'}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[{lang:'en-US',localService:true,name:'QA voice',voiceURI:'qa-voice',default:true}]});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};window.qaUtterances=[];speechSynthesis.speak=u=>{window.qaUtterances.push(u.text);u.onstart?.();setTimeout(()=>u.onend?.(),u.text.startsWith('Thanks for your time')?5000:200)};"""
ANSWERS=[
'I would test at 200 percent zoom. I would check that fields wrap and scroll vertically to reach the submit button. I would verify the logical keyboard order.',
'I would tab through the fields in logical order and make sure the form reflows with no clipped controls.',
'I would cancel the older request with AbortController and ensure only the latest request updates the selected role.',
'I would delay the first network request until the second response returns, then verify that the older response arrives last.',
'I would use a semantic button with accessible name Mute microphone, set aria-pressed for current state, and test Enter and Space with a keyboard.',
'I would navigate with Tab, press Enter and Space, and verify a screen reader announces the changed muted state.',
'I would reproduce the defect with keyboard navigation, inspect the semantic trigger and aria-expanded state.',
'I would reproduce the failure, then inspect whether the trigger is a real button with the correct keyboard handler.',
'I would inspect the network panel and performance trace to measure payload size, rendering and request timing.',
'I would check whether the slowdown is during initial loading or later scrolling and compare network waterfall timings.',
'I would retain the entered values, show an accessible error, allow retry and prevent duplicate submission.',
'I would test small and large viewports, keyboard focus, zoom and the controls on actual devices.',
'I would improve my accessibility testing and practise with keyboard navigation.',
'I would focus on measurable results and verify the outcome with a focused regression test.'
]
def state(sid):
 p=Path(Path(os.environ['TEMP'],'ic-final-qa-db.txt').read_text().strip()).resolve();assert p.name=='guest.sqlite' and p.parent.name.startswith('ic-guest-') and p.parent.parent==Path(os.environ['TEMP']).resolve()
 with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True) as c:return json.loads(c.execute('select state from guest_interviews where id=?',(sid,)).fetchone()[0])
errors=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
 c=b.new_context(viewport={'width':390,'height':844},permissions=['camera','microphone']);c.add_init_script(FAKE);p=c.new_page();p.set_default_timeout(18000);p.on('pageerror',lambda e:errors.append(str(e)))
 def ready():p.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot')",timeout=8000)
 def start(seconds):
  p.goto(BASE+'/guest/setup');ready();s=p.locator('#guest-role-search');s.fill('Backend Developer');p.get_by_role('option',name='Backend Developer',exact=True).click();p.locator('[data-track="role-core"]').click()
  if seconds==900:p.locator('#mode-full-card').click()
  else:p.locator(f'[data-quick-min="{seconds//60} min"]').click()
  p.locator('#camera-toggle').click();expect(p.locator('#camera-toggle')).to_have_attribute('aria-pressed','true',timeout=16000)
  complete_device_checks(p)
  p.locator('#enter-room-btn').click();p.wait_for_url('**/guest/studio/*');ready();sid=p.url.rsplit('/',1)[-1]
  p.locator('#call-start').click();p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=20000)
  return sid
 sid=start(60);main=p.locator('#main');texts=[HTTP_ANSWER,RACE_ANSWER,"I would store the term ID in each enrollment and enforce a composite unique constraint on student ID, course ID, and term ID."]
 for i,t in enumerate(texts):
  p.locator('.call-stage[data-listening=true]').wait_for(timeout=20000)
  if i==2:
   assert any('One last question.' in utterance for utterance in p.evaluate('window.qaUtterances')),'Final-question cue missing'
   p.evaluate("window.closingCamera=document.querySelector('#camera-preview').srcObject.getVideoTracks()[0]")
  p.evaluate("t=>{window.rec.onspeechstart?.();window.rec.onspeechend?.();window.rec.onresult({results:[Object.assign([{transcript:t}],{isFinal:true})]})}",t);p.locator('#send-turn').click()
  if i<2:expect(p.locator('#question-count')).to_contain_text(f'{i+2} of 3',timeout=18000)
 expect(main).to_have_attribute('data-call-phase','closing',timeout=8000);assert p.evaluate("window.closingCamera.readyState==='ended'");expect(main).to_have_attribute('data-listening','false');assert state(sid)['finished'];assert len(state(sid)['answers'])==3;assert [a['coverage']['matched'] for a in state(sid)['answers']]==[3,3,2];assert all(a['coaching'] for a in state(sid)['answers'])
 expect(p.locator('#continue-feedback')).to_be_visible();assert any('Thanks for your time' in u for u in p.evaluate('window.qaUtterances'));p.locator('#continue-feedback').click();p.wait_for_url('**/guest/score/'+sid,timeout=15000);ready()
 assert '89 / 100' in p.content();assert all(t not in p.content() for t in texts);anon=b.new_context();assert anon.request.get(BASE+'/guest/report/'+sid,max_redirects=0).status in (403,404);anon.close()
 p.locator(f'a[href="/register?view=guest-report&id={sid}"]:visible').first.click();p.wait_for_url('**/register?view=guest-report&id='+sid);ready()
 email='closing-qa-'+uuid4().hex[:10]+'@example.com';password=uuid4().hex+"Aa1!QaSynthetic";f=p.locator('#connected-register');f.locator('[name=name]').fill('Closing QA');f.locator('[name=email]').fill(email);f.locator('[name=password]').fill(password);f.locator('#agree-terms').check();f.locator('button[type=submit]').click();p.wait_for_url('**/verify-email*');ready();expect(p.locator('#panel-otp')).to_be_visible();p.locator('#connected-verify button[type=submit]').click();p.wait_for_url('**/login*');ready()
 f=p.locator('#connected-login');f.locator('[name=email]').fill(email);f.locator('[name=password]').fill(password);f.locator('button[type=submit]').click();p.wait_for_url('**/guest/report/'+sid,timeout=25000);ready();expect(p.locator('[data-report-question]')).to_have_count(3)
 for tab in 'analytics breakdown agents stress expression confidence accuracy questions goals articles history'.split():
  if p.locator('#report-mobile-select').is_visible():p.locator('#report-mobile-select').select_option(tab)
  else:p.locator('#category-'+tab).click()
  expect(p.locator('#panel-'+tab)).to_be_visible()
  if tab=='agents':
   for agent in ['stress','expression','confidence','accuracy']:expect(p.locator('#agent-'+agent)).to_contain_text('Next practice')
   for w,h in [(390,844),(1366,650)]:
    p.set_viewport_size({'width':w,'height':h});assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+2');p.screenshot(path=str(Path(os.environ['TEMP'],f'ic-agent-evidence-{w}.png')),full_page=True)
   p.set_viewport_size({'width':390,'height':844})
 if p.locator('#report-mobile-select').is_visible():p.locator('#report-mobile-select').select_option('questions')
 else:p.locator('#category-questions').click()
 first=p.locator('[data-report-question]').first
 if first.locator('summary').count() and first.get_attribute('open') is None:first.locator('summary').click()
 expect(first).to_contain_text(texts[0]);p.goto(BASE+'/guest/history');ready();expect(p.locator('[data-history-row]')).to_have_count(1);assert p.locator(f'a[href="/guest/report/{sid}"]').count()>0
 assert not errors,errors;print('BACKEND SCORING QA PASS: 3/3, 3/3, 2/3 = 89/100; immediate coaching, guest privacy, OTP, 11 report categories, four agent actions, exact saved history',flush=True);b.close()
