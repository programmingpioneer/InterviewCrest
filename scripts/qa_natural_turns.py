
from scripts.qa_guest_devices import complete_device_checks
﻿"""Isolated Edge voice-turn acceptance, using synthetic speech/device events only."""
from pathlib import Path
import os,sqlite3,json,time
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
 sid=start(300)
 stage=p.locator('.call-stage');badge=p.locator('#ai-stage-badge-text');question=p.locator('#question-count')
 expect(badge).to_have_text('Listening to you');expect(p.locator('#turn-clock-label')).to_have_text('Waiting for you to speak')
 expect(p.locator('#ai-stage-status-text')).to_contain_text('Take your time',timeout=12000)
 assert len(state(sid)['answers'])==0
 p.evaluate("window.rec.onspeechstart?.();window.rec.onspeechend?.();window.rec.onresult({results:[Object.assign([{transcript:'I would start by'}],{isFinal:true})]})")
 expect(stage).to_have_attribute('data-quiet-window-ms','5000');expect(p.locator('#pause-timer-text')).to_contain_text('5.0s');expect(p.locator('#turn-clock-label')).to_have_text('Answer time remaining')
 p.wait_for_timeout(3300);assert len(state(sid)['answers'])==0
 p.evaluate("window.rec.onspeechstart?.();window.rec.onresult({results:[Object.assign([{transcript:'I would start by'}],{isFinal:true}),Object.assign([{transcript:'checking the logs'}],{isFinal:false})]});window.rec.onspeechend?.()")
 expect(stage).not_to_have_attribute('data-quiet-window-ms','5000');p.wait_for_timeout(3300);assert len(state(sid)['answers'])==0
 first='I would start by checking the logs.';t=time.monotonic();p.evaluate("t=>window.rec.onresult({results:[Object.assign([{transcript:t}],{isFinal:true})]})",first)
 expect(stage).to_have_attribute('data-quiet-window-ms','3000');expect(question).to_contain_text('2 of 6',timeout=12000);elapsed=time.monotonic()-t
 assert 2.8<=elapsed<12,elapsed;assert [a['text'] for a in state(sid)['answers']]==[first]
 print(f'Normal final caption to next question: {elapsed:.2f}s (synthetic, includes 3s pause)',flush=True)
 stage.locator('xpath=.').wait_for();p.locator('.call-stage[data-listening=true]').wait_for(timeout=20000)
 sizes=[(320,650),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(398,650)]
 for w,h in sizes:
  p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(150)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(w,h)
  assert p.locator('#header-end-btn').is_visible(),(w,h)
  if w in (390,1366):p.screenshot(path=str(Path(os.environ['TEMP'],f'ic-natural-turns-{w}.png')),full_page=True)
 p.set_viewport_size({'width':390,'height':844})
 for i,text in enumerate(ANSWERS[1:6],1):
  p.locator('.call-stage[data-listening=true]').wait_for(timeout=20000)
  p.evaluate("t=>{window.rec.onspeechstart?.();window.rec.onspeechend?.();window.rec.onresult({results:[Object.assign([{transcript:t}],{isFinal:true})]})}",text)
  p.locator('#send-turn').click()
  if i<5:expect(question).to_contain_text(f'{i+2} of 6',timeout=18000)
  else:p.wait_for_url('**/guest/score/'+sid,timeout=25000)
 d=state(sid);assert d['finished'] and [a['text'] for a in d['answers']]==[first]+ANSWERS[1:6];assert not errors,errors
 print('BROWSER NATURAL TURN PASS: nudge, 5s grace, interim hold, 3s auto-submit, 5 manual submissions, same score, 11 layout states, zero JS errors',flush=True);b.close()
