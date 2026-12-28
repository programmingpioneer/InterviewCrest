"""Real browser setup check: every selectable voice is live-eligible."""
from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import os
base=os.environ.get('IC_GALLERY_QA_BASE','http://localhost:8777')
sizes=[(320,568),(360,800),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390),(1024,600),(398,650)]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True);p=b.new_page(viewport={'width':1366,'height':768});errors=[];p.on('pageerror',lambda e:errors.append(str(e)));p.goto(base+'/guest/setup');p.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot')")
 sel=p.locator('#voice-select');btn=p.locator('#btn-preview-voice');note=p.locator('#voice-selection-note');status=p.locator('#voice-preview-status');section=p.locator('.ic-voice-settings');expect(sel.locator('optgroup option')).not_to_have_count(0,timeout=10000);assert sel.locator('option[value^="sample:"]').count()==0
 values=sel.locator('optgroup option').evaluate_all('(nodes)=>nodes.map(n=>n.value)');actual=p.evaluate("speechSynthesis.getVoices().filter(v=>v.localService&&/^en/i.test(v.lang)).map(v=>v.voiceURI||v.name)");assert set(values)==set(actual)
 for w,h in sizes:
  p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(100);assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(w,h)
  for loc in [sel,btn,p.locator('#speed-options')]:
   box=loc.bounding_box();assert box and box['x']>=0 and box['x']+box['width']<=w+1 and box['height']>=40,(w,h,box)
  if w in (390,1366):section.scroll_into_view_if_needed();section.screenshot(path=str(Path(os.environ['TEMP'],f'ic-live-voice-{w}.png')))
 for value in values:
  sel.select_option(value);expect(note).to_contain_text('Same voice');assert p.evaluate("JSON.parse(sessionStorage.getItem('ic:guest-audio')).voice")==value;btn.click();expect(status).to_contain_text('Sample finished',timeout=16000)
 selected=sel.input_value();p.reload();expect(sel).to_have_value(selected,timeout=10000);assert not errors,errors;print(f'LIVE VOICE SETUP PASS: {len(values)} local voices actually played; 12 responsive layouts, selection persists',flush=True);b.close()
