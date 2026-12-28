
from scripts.qa_guest_devices import complete_device_checks
﻿"""Isolated Edge voice-turn acceptance, using synthetic speech/device events only."""
from pathlib import Path
import os,sqlite3,json
from playwright.sync_api import sync_playwright,expect
BASE='http://localhost:8776'
FAKE="""window.SpeechRecognition=class{static async available(){return 'available'}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[{lang:'en-US',localService:true,name:'QA voice',voiceURI:'qa-voice',default:true}]});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};window.qaUtterances=[];speechSynthesis.speak=u=>{window.qaUtterances.push(u.text);u.onstart?.();setTimeout(()=>u.onend?.(),70)};"""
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
  p.goto(BASE+'/guest/setup');ready();s=p.locator('#guest-role-search');s.fill('Frontend Developer');p.get_by_role('option',name='Frontend Developer',exact=True).click();p.locator('[data-track="role-core"]').click()
  if seconds==900:p.locator('#mode-full-card').click()
  else:p.locator('[data-quick-min="5 min"]').click()
  p.locator('#camera-toggle').click();expect(p.locator('#camera-toggle')).to_have_attribute('aria-pressed','true',timeout=16000)
  complete_device_checks(p)
  p.locator('#enter-room-btn').click();p.wait_for_url('**/guest/studio/*');ready();sid=p.url.rsplit('/',1)[-1]
  p.locator('#call-start').click();p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=20000)
  return sid
 for seconds,count in [(300,6),(900,14)]:
  sid=start(seconds);first=state(sid);assert first['dialogue_version']=='dialogue-v1' and first['dialogue_variant']==0 and len(first['questions'])==count
  assert any('AI practice interviewer' in u for u in p.evaluate('window.qaUtterances'))
  for i,text in enumerate(ANSWERS[:count]):
   p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=20000)
   expect(p.locator('#question-count')).to_contain_text(f'{i+1} of {count}')
   if i in (1,3,5):assert any('You mentioned' in u for u in p.evaluate('window.qaUtterances')),(i,p.evaluate('window.qaUtterances'))
   p.evaluate('window.rec.onspeechstart?.()');expect(p.locator('#turn-clock-label')).to_have_text('Answer time remaining',timeout=5000)
   p.evaluate('''t=>{window.rec.onspeechend?.();window.rec.onresult({resultIndex:0,results:[Object.assign([{transcript:t}],{isFinal:true})]})}''',text)
   expect(p.locator('#send-turn')).to_be_enabled(timeout=2500);p.locator('#send-turn').click()
   if i+1<count:expect(p.locator('#question-count')).to_contain_text(f'{i+2} of {count}',timeout=18000)
   else:p.wait_for_url('**/guest/score/'+sid,timeout=25000)
  d=state(sid);assert d['finished'] and [a['text'] for a in d['answers']]==ANSWERS[:count];assert d['questions'][3]['dialogue_cue']=='You mentioned request cancellation.';assert len(d['answers'])==count
  print('Browser',seconds,'seconds:',count,'voice answers saved, grounded spoken cues and score page',flush=True)
  if seconds==300:quick=first['questions'][0]['text']
 sid=start(300);d=state(sid);assert d['dialogue_variant']==1 and d['questions'][0]['text']!=quick
 p.locator('#header-end-btn').click();expect(p.locator('#end-modal')).to_be_visible();p.locator('#confirm-end-interview-btn').click() if p.locator('#confirm-end-interview-btn').count() else p.locator('#end-modal button').filter(has_text='End').last.click();p.wait_for_url('**/guest/score/*',timeout=20000)
 assert not errors,errors;b.close()
 print('BROWSER DIALOGUE PASS: 5 and 15 minute complete, repeat variety, no browser errors',flush=True)
