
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
 sid=start(300);expect(p.locator('#ai-orb')).not_to_be_visible();expect(p.locator('[data-room-state="listening"]')).to_have_attribute('data-active','true');expect(p.locator('#ic-turn-rail [data-room-state]:visible')).to_have_count(1);stage=p.get_by_role('region',name='Live voice and camera call stage');dock=p.get_by_role('region',name='Call controls');captions=p.get_by_role('region',name='Automatic Captions')
 sizes=[(1366,650),(1366,768),(1280,600),(1024,600),(1024,768),(1440,900),(1920,1080),(768,1024),(844,390),(320,650),(360,740),(390,844),(398,650),(430,932)]
 for w,h in sizes:
  p.set_viewport_size({'width':w,'height':h});p.evaluate("window.scrollTo({top:0,behavior:'instant'})");p.wait_for_timeout(120)
  sb=stage.bounding_box();db=dock.bounding_box();cb=captions.bounding_box();assert abs(sb['x']+(sb['width']/2)-(w/2))<4,(w,h,'stage not centered',sb)
  assert db['y']>=0 and db['y']+db['height']<=h+1,(w,h,'controls require scroll',db)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),(w,h,'overflow')
  if w>=1024 and h>=650:assert db['y']>=sb['y']+sb['height']-1,(w,h,'dock overlaps stage')
  assert cb['y']>sb['y'],(w,h,'captions not below stage');rail=p.locator('#ic-turn-rail').bounding_box();ai=p.locator('#ai-call-tile').bounding_box();assert rail['y']+rail['height']<=ai['y']+1,(w,h,'turn status should be above participant tiles')
  if w in (390,1366,844):p.screenshot(path=str(Path(os.environ['TEMP'],f'ic-centered-room-{w}-{h}.png')))
 print('CENTERED ROOM PASS: 14 viewports, centered stage, controls visible without scrolling, captions below, no horizontal overflow',flush=True)
 p.set_viewport_size({'width':390,'height':844});p.evaluate("window.scrollTo({top:0,behavior:'instant'})")
 for i,text in enumerate(ANSWERS[:6]):
  p.locator('.call-stage[data-listening=true]').wait_for(timeout=20000);p.evaluate("t=>{window.rec.onspeechstart?.();window.rec.onspeechend?.();window.rec.onresult({results:[Object.assign([{transcript:t}],{isFinal:true})]})}",text);p.locator('#send-turn').click()
  if i<5:expect(p.locator('#question-count')).to_contain_text(f'{i+2} of 6',timeout=18000)
  else:p.wait_for_url('**/guest/score/'+sid,timeout=25000)
 assert state(sid)['finished'] and len(state(sid)['answers'])==6;assert not errors,errors;print('VOICE FLOW PASS: six simulated answers and same report',flush=True);b.close()
