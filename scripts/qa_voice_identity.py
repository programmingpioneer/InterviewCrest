
from scripts.qa_guest_devices import complete_device_checks
﻿"""Isolated Edge voice-turn acceptance, using synthetic speech/device events only."""
from pathlib import Path
import os,sqlite3,json,time
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
BASE='http://localhost:8776'
FAKE="""window.SpeechRecognition=class{static async available(){return 'available'}start(){window.rec=this;this.onstart?.()}stop(){this.onend?.()}abort(){}};SpeechRecognition.prototype.processLocally=true;window.qaVoices=['David','Mark','Zira'].map((n,i)=>({lang:'en-US',localService:true,name:'Microsoft '+n+' - English (United States)',voiceURI:'qa-'+n,default:i===0}));Object.defineProperty(speechSynthesis,'getVoices',{value:()=>window.qaVoices});window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};window.qaUtterances=[];window.qaSpeech=[];speechSynthesis.speak=u=>{window.qaUtterances.push(u.text);window.qaSpeech.push({voice:u.voice?.voiceURI,rate:u.rate,volume:u.volume,text:u.text});if(location.pathname.includes('/guest/studio/'))sessionStorage.setItem('qa-room-voices',JSON.stringify(window.qaSpeech));u.onstart?.();setTimeout(()=>u.onend?.(),200)};"""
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
  else:p.locator(f'[data-quick-min="{seconds//60} min"]').click()
  expect(p.locator('#voice-select optgroup[label="Male"] option')).to_have_count(2);expect(p.locator('#voice-select optgroup[label="Female"] option')).to_have_count(1);expect(p.locator('#voice-select option[value^="sample:"]')).to_have_count(0);p.locator('#voice-select').select_option('qa-Mark');p.locator('#btn-preview-voice').click();expect(p.locator('#voice-preview-status')).to_contain_text('Sample finished',timeout=8000);assert p.evaluate('window.qaSpeech.at(-1).voice')=='qa-Mark';p.locator('#camera-toggle').click();expect(p.locator('#camera-toggle')).to_have_attribute('aria-pressed','true',timeout=16000)
  complete_device_checks(p)
  p.locator('#enter-room-btn').click();p.wait_for_url('**/guest/studio/*');ready();sid=p.url.rsplit('/',1)[-1]
  assert p.evaluate("JSON.parse(sessionStorage.getItem('ic:guest-audio:'+document.querySelector('#main').dataset.guest)).voice")=='qa-Mark';p.evaluate("sessionStorage.setItem('ic:guest-audio',JSON.stringify({voice:'qa-Zira',rate:'1.25'}))");p.locator('#call-start').click();p.locator('.call-stage[data-call-state=active][data-listening=true]').wait_for(timeout=20000)
  return sid
 sid=start(60);assert all(x['voice']=='qa-Mark' for x in p.evaluate('window.qaSpeech'));assert p.evaluate('window.qaSpeech[0].volume')==0.9
 p.evaluate("window.savedVoices=window.qaVoices;window.qaVoices=window.qaVoices.filter(v=>v.voiceURI!=='qa-Mark');speechSynthesis.dispatchEvent(new Event('voiceschanged'))")
 count=p.evaluate('window.qaSpeech.length');p.locator('#read-question').click();expect(p.locator('#playback-status')).to_contain_text('Selected voice unavailable');assert p.evaluate('window.qaSpeech.length')==count
 p.evaluate("window.qaVoices=window.savedVoices;speechSynthesis.dispatchEvent(new Event('voiceschanged'))")
 p.locator('#read-question').click();p.locator('.call-stage[data-listening=true]').wait_for(timeout=15000)
 for i,text in enumerate(ANSWERS[:3]):
  p.locator('.call-stage[data-listening=true]').wait_for(timeout=20000);p.evaluate("t=>{window.rec.onspeechstart?.();window.rec.onspeechend?.();window.rec.onresult({results:[Object.assign([{transcript:t}],{isFinal:true})]})}",text);p.locator('#send-turn').click()
  if i<2:expect(p.locator('#question-count')).to_contain_text(f'{i+2} of 3',timeout=18000)
  else:p.wait_for_url('**/guest/score/'+sid,timeout=15000)
 assert len(state(sid)['answers'])==3;spoken=p.evaluate("JSON.parse(sessionStorage.getItem('qa-room-voices'))");assert all(u['voice']=='qa-Mark' for u in spoken) and any(u['text'].startswith('Thanks for your time') for u in spoken),spoken;assert not errors,errors;print('VOICE LOCK PASS: male/female options, real live choices only, preview and per-session voice, missing voice no substitution, three answer flow',flush=True);b.close()
