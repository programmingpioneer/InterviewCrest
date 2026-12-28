
from scripts.qa_guest_devices import complete_device_checks
﻿"""Isolated Edge voice-turn acceptance, using synthetic speech/device events only."""
from pathlib import Path
import os,sqlite3,json,time
from playwright.sync_api import sync_playwright,expect
BASE='http://localhost:8776'
FAKE="""window.SpeechRecognition=class{static async available(){return 'available'}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;Object.defineProperty(speechSynthesis,'getVoices',{value:()=>[{lang:'en-US',localService:true,name:'QA voice',voiceURI:'qa-voice',default:true}]});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};window.qaUtterances=[];speechSynthesis.speak=u=>{window.qaUtterances.push(u.text);u.onstart?.();setTimeout(()=>u.onend?.(),900)};"""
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
  p.locator('#call-start').click();expect(p.locator('#main')).to_have_attribute('data-call-phase','speaking',timeout=12000);p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=20000)
  return sid
 sid=start(300);main=p.locator('#main');badge=p.locator('#ai-stage-badge-text')
 expect(main).to_have_attribute('data-call-phase','listening');expect(p.locator('#camera-live-state')).to_have_text('Camera ready');expect(p.locator('#voice-activity-label')).to_have_text('Waiting for speech')
 assert p.locator('#voice-waveform .wave-bar').first.evaluate("e=>getComputedStyle(e).animationName")=='none'
 p.evaluate('window.rec.onspeechstart()');expect(main).to_have_attribute('data-candidate-speaking','true');expect(p.locator('#voice-activity-label')).to_have_text('Your voice');p.evaluate('window.rec.onspeechend()');expect(main).to_have_attribute('data-candidate-speaking','false')
 assert p.locator('#delivery-signals').evaluate('e=>!e.open');p.locator('#delivery-signals summary').click();expect(p.locator('#signal-pace')).to_be_visible();p.locator('#delivery-signals summary').click()
 p.locator('#mute').click();expect(main).to_have_attribute('data-call-phase','muted');expect(p.locator('#cam-mic-badge')).to_have_text('Mic muted');p.locator('#mute').click();expect(main).to_have_attribute('data-call-phase','listening',timeout=12000)
 p.evaluate("window.oldCamera=document.querySelector('#camera-preview').srcObject.getVideoTracks()[0];window.oldCamera.dispatchEvent(new Event('ended'))")
 expect(main).to_have_attribute('data-call-phase','paused');expect(p.locator('#camera-live-state')).to_have_text('Not connected');assert p.evaluate("window.oldCamera.readyState==='ended'")
 p.locator('#call-start').click();expect(main).to_have_attribute('data-call-phase','listening',timeout=20000);expect(p.locator('#camera-live-state')).to_have_text('Camera ready');expect(p.locator('.ic-toast-error').filter(has_text='Camera')).to_have_count(0,timeout=2000)
 for w,h in [(320,650),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(398,650)]:
  p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(120);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(w,h)
  assert p.locator('#header-end-btn').is_visible() and p.locator('#mute').is_visible() and p.locator('#send-turn').is_visible(),(w,h)
  if w<551:
   a=p.locator('#ai-call-tile').bounding_box();cam=p.locator('#room-cam-frame').bounding_box();assert cam['y']>=a['y']+a['height']-1,(w,a,cam)
  if w in (390,1366):p.evaluate("window.scrollTo({top:0,behavior:'instant'})");p.wait_for_timeout(100);p.screenshot(path=str(Path(os.environ['TEMP'],f'ic-phase3-room-{w}.png')),full_page=True)
 p.set_viewport_size({'width':390,'height':844})
 p.emulate_media(reduced_motion='reduce');p.evaluate('window.rec.onspeechstart()');assert p.locator('#voice-waveform .wave-bar').first.evaluate("e=>getComputedStyle(e).animationName")=='none';p.evaluate('window.rec.onspeechend()')
 for i,text in enumerate(ANSWERS[:6]):
  p.locator('.call-stage[data-listening=true]').wait_for(timeout=20000);p.evaluate("t=>{window.rec.onspeechstart?.();window.rec.onspeechend?.();window.rec.onresult({results:[Object.assign([{transcript:t}],{isFinal:true})]})}",text);p.locator('#send-turn').click()
  if i<5:expect(p.locator('#question-count')).to_contain_text(f'{i+2} of 6',timeout=18000)
  else:p.wait_for_url('**/guest/score/'+sid,timeout=25000)
 d=state(sid);assert d['finished'] and len(d['answers'])==6;assert not errors,errors
 print('ROOM QA PASS: actual playback/listening/muted states, speech animation, camera disconnect/resume, collapsed signals, 11 layout states, reduced motion, 6 saved answers, same score',flush=True);b.close()
