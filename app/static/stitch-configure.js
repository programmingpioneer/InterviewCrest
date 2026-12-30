(() => {
 "use strict";
 const $=id=>document.getElementById(id), form=$("guest-setup");if(!form)return;
 const role=form.elements.role, focus=form.elements.focus, levels=[...form.querySelectorAll('input[name=level]')], durations=[...form.querySelectorAll('input[name=duration_seconds]')];
 const cards=[...form.querySelectorAll(".level-card")], modes=[...form.querySelectorAll(".mode-card")], quick=[...form.querySelectorAll(".quick-min-btn")];
 const trackField=$("selected-focus-tracks"),focusGrid=$("role-focus-options"),focusStatus=$("focus-options-status"),focusRetry=$("focus-options-retry");
 let chips=[],chosen=[],focusState="empty",focusKey=null,focusController=null,firstFocus=true;
 const initialTrack=trackField.value.split(",")[0];
 const levelGroup=v=>v==="entry"||v==="student"?"student":v==="senior"||v==="lead"?"senior":"mid";
 let quickLength=Number(form.elements.duration_seconds.value)===60?60:300;
 const change=el=>el.dispatchEvent(new Event("change",{bubbles:true}));
 function selectRadio(list,v){const el=list.find(x=>x.value===String(v));if(el&&!el.checked){el.checked=true;change(el);}update();}
 function active(card,on,kind){card.setAttribute("aria-pressed",String(on));card.classList.remove("bg-cobalt-soft/60","border-2","border-cobalt");card.classList.add("bg-canvas","border","border-border-hairline");const icon=card.querySelector("."+kind+"-check"),wrap=card.querySelector("."+kind+"-icon-wrap"),title=card.querySelector("."+kind+"-title");if(icon){icon.textContent=on?"check_circle":"radio_button_unchecked";icon.classList.remove("text-cobalt");icon.classList.add("text-border-hairline");}if(wrap){wrap.classList.remove("bg-cobalt","text-surface-white");wrap.classList.add("bg-surface-white","border","border-border-hairline","text-ink-muted");}if(title){title.classList.remove("text-cobalt");title.classList.add("text-ink");}}
 function put(id,t){const el=$(id);if(el&&el.textContent!==t)el.textContent=t;}
 function update(){
  const current=role.selectedOptions[0], level=form.elements.level.value, duration=Number(form.elements.duration_seconds.value), group=levelGroup(level);
  form.querySelectorAll("[data-role-pick]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.rolePick===role.value)));
  cards.forEach(c=>active(c,c.dataset.level===group,"level"));
  chips.forEach(c=>{const on=chosen.includes(c.dataset.track);c.setAttribute("aria-pressed",String(on));c.classList.remove("bg-cobalt-soft","border-cobalt","text-cobalt");c.classList.add("bg-canvas","border-border-hairline","text-ink-muted");c.querySelector(".material-symbols-outlined").textContent=on?"check_circle":"add_circle_outline";});
  put("focus-count-label",chosen.length?chosen.length+" selected":"Select one");
  modes.forEach(c=>active(c,(c.id==="mode-full-card")===(duration===900),"mode"));
  quick.forEach(c=>{c.classList.remove("bg-cobalt","text-surface-white");c.classList.add("text-ink","hover:bg-canvas");c.setAttribute("aria-pressed",String(parseInt(c.dataset.quickMin)*60===quickLength));});
  const custom=form.elements.custom_role?.value||"",displayRole=role.value?(custom||current.textContent):"Select a job title";put("summary-role",displayRole);
  put("summary-level",levels.find(x=>x.checked)?.parentElement.textContent.trim()||"");
  put("summary-mode",(duration===900?"Full Interview":"Quick Practice")+" ("+duration/60+" min)");put("summary-duration-badge",duration/60+" min");
  const list=$("summary-focus-list");list.replaceChildren(...chosen.map(v=>{const chip=chips.find(c=>c.dataset.track===v),tag=document.createElement("span");tag.className="px-2.5 py-1 rounded-full bg-canvas border border-border-hairline font-body text-label-sm text-ink";tag.textContent=chip.lastElementChild.textContent;return tag;}));
  put("summary-prompt-preview",$("article-practice-context")?.dataset.question||(custom?"Describe a real challenge relevant to "+custom+" and explain your approach.":role.value?current.dataset.question:"Select a job title to preview a sample question."));
  const focusLabel=chips.find(c=>c.dataset.track===chosen[0])?.lastElementChild.textContent||(focusState==="loading"?"Preparing focus options":"Choose a focus");
  const context=form.elements.interview_context?.value.trim()||"";
  const count=({60:3,300:6,900:14})[duration];
  put("summary-interview-instructions",role.value?count+" questions for "+displayRole+" ("+(levels.find(x=>x.checked)?.parentElement.textContent.trim()||level)+") focused on "+focusLabel+". The question plan and evaluation criteria are prepared before entering."+(custom&&context?" Private context: "+context:""):"Choose a job title to prepare your interview.");
  const note=$("custom-plan-note");if(note)note.hidden=!custom;
 }
 form.addEventListener("change",update);
 form.querySelectorAll("[data-role-pick]").forEach(b=>b.addEventListener("click",()=>{role.value=b.dataset.rolePick;change(role);}));
 $("clear-role-btn").addEventListener("click",()=>{$("guest-role-search").value="";$("guest-role-search").dispatchEvent(new Event("input",{bubbles:true}));$("guest-role-search").focus();});
 cards.forEach(c=>c.addEventListener("click",()=>selectRadio(levels,c.dataset.level)));
 function syncTracks(){
  const chip=chips.find(c=>c.dataset.track===chosen[0]);
  trackField.value=chip?chip.dataset.track:"";
  if(chip)focus.value=chip.dataset.family;
  change(trackField);
 }
 function setFocusState(state,text){
  focusState=state;focusGrid.setAttribute("aria-busy",String(state==="loading"));
  if(state==="loading"){for(let i=0;i<4;i++){const placeholder=document.createElement("span");placeholder.className="ic-focus-skeleton";placeholder.setAttribute("aria-hidden","true");focusGrid.append(placeholder);}}
  else focusGrid.querySelectorAll(".ic-focus-skeleton").forEach(el=>el.remove());
  focusStatus.textContent=text;focusRetry.hidden=state!=="error";
  update();syncReady();
 }
 function refreshFocus(force=false){
  const article=form.elements.article?.value||"",custom=form.elements.custom_role?.value||"";
  const key=JSON.stringify([role.value,custom,article]);
  if(!force&&key===focusKey)return;
  focusKey=key;focusController?.abort();focusController=null;
  const keep=firstFocus?initialTrack:null;firstFocus=false;
  chips=[];chosen=[];trackField.value="";focusGrid.replaceChildren();
  if(!role.value){setFocusState("empty","Select a job title to see relevant focus options.");return;}
  setFocusState("loading","Loading relevant interview focus options...");
  const controller=new AbortController();focusController=controller;
  const timer=setTimeout(()=>controller.abort(),10000);
  fetch("/api/v1/guest-interviews/focus-options",{method:"POST",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify({role:Number(role.value),custom_role:custom,article}),signal:controller.signal})
   .then(async response=>{if(!response.ok)throw Error("Focus unavailable");return response.json();})
   .then(result=>{
    if(focusKey!==key||focusController!==controller)return;
    const families=new Set([...focus.options].map(o=>o.value)),seen=new Set();
    const options=Array.isArray(result.options)?result.options.filter(x=>x&&typeof x.id==="string"&&typeof x.label==="string"&&families.has(x.family)&&!seen.has(x.id)&&(seen.add(x.id),true)):[];
    if(!options.length)throw Error("No focus options");
    for(const opt of options){
     const c=document.createElement("button");c.type="button";c.dataset.track=opt.id;c.dataset.family=opt.family;
     c.setAttribute("aria-pressed","false");c.setAttribute("aria-label",opt.label);
     c.className="focus-chip px-3.5 py-2 rounded-full bg-canvas border border-border-hairline text-ink-muted font-body text-label-sm inline-flex items-center gap-1.5 transition-colors";
     const icon=document.createElement("span");icon.className="material-symbols-outlined text-base";icon.setAttribute("aria-hidden","true");icon.textContent="add_circle_outline";
     const label=document.createElement("span");label.className="ic-focus-label";label.textContent=opt.label;
     c.append(icon,label);focusGrid.append(c);chips.push(c);
     c.addEventListener("click",()=>{if(chosen[0]!==opt.id){chosen=[opt.id];syncTracks();}});
    }
    chosen=[options.find(x=>x.id===keep)?.id||options.find(x=>x.id===result.default_id)?.id||options[0].id];
    setFocusState("ready","Focus options tailored to your selected interview.");syncTracks();
   })
   .catch(()=>{
    if(focusKey===key&&focusController===controller)setFocusState("error","Could not load focus options. Check your connection and retry.");
   })
   .finally(()=>clearTimeout(timer));
 }
 role.addEventListener("change",()=>refreshFocus());
 focusRetry.addEventListener("click",()=>refreshFocus(true));
 modes.forEach(c=>{const choose=()=>selectRadio(durations,c.id==="mode-full-card"?900:quickLength);c.addEventListener("click",choose);c.addEventListener("keydown",e=>{if(e.target===c&&(e.key==="Enter"||e.key===" ")){e.preventDefault();choose();}});});
 quick.forEach(c=>c.addEventListener("click",e=>{e.stopPropagation();quickLength=parseInt(c.dataset.quickMin)*60;selectRadio(durations,quickLength);}));
 document.querySelectorAll("[data-footer-role]").forEach(a=>a.addEventListener("click",()=>{const o=[...role.options].find(x=>x.textContent.trim()===a.dataset.footerRole);if(o){role.value=o.value;change(role);}}));
 const mic=$("mic-toggle"),cam=$("camera-toggle"),video=$("camera-preview");
 const summaryTiles=$("summary-cam-tile").parentElement.children;
 function tile(el,on,msg){el.classList.toggle("bg-teal-soft/70",on);el.classList.toggle("bg-canvas",!on);el.lastElementChild.textContent=msg;el.lastElementChild.classList.toggle("text-teal",on);el.lastElementChild.classList.toggle("text-ink-muted",!on);}
 function deviceState(){const m=mic.getAttribute("aria-pressed")==="true",tested=window.ICMicCheck?.ready()===true,c=cam.getAttribute("aria-pressed")==="true";put("camera-pill",c?"Ready":"Not tested");$("camera-pill").dataset.ready=String(window.ICCamera?.ready()===true);put("camera-preview-badge",c?"Preview active":"Preview off");put("camera-preview-caption",c?"":"Test camera to check framing");put("mic-db-label",m?"LISTENING":"IDLE");$("camera-live-dot").style.background=c?"#006a61":"#6b7280";$("camera-icon-box").querySelector("span").textContent="videocam";}
 const obs=new MutationObserver(deviceState);obs.observe(mic,{attributes:true,attributeFilter:["aria-pressed"]});obs.observe(cam,{attributes:true,attributeFilter:["aria-pressed"]});obs.observe($("ic-camera-tip"),{childList:true,characterData:true,subtree:true});
 let attentionTimer=0,attentionTarget=null;
 const enter=$("enter-room-btn"),header=document.querySelector('[data-public-practice][href="#enter-room-btn"]');
 function issues(){
  const list=[],add=(label,detail,target)=>list.push({label,detail,target});
  if(!role.value)add("Job title","Choose a job title.","guest-role-search");
  else if(focusState!=="ready"||chosen.length!==1)add("Interview focus",focusState==="error"?"Retry focus options.":"Choose one focus.","role-focus-options");
  if(!window.icLiveVoicePreference?.())add("Interviewer voice","Select an available voice.","voice-picker-trigger");
  if(!window.ICMicCheck?.ready())add("Microphone","Test your microphone.","ic-mic-check-card");
  if(!window.ICSetupDevices?.speakerReady())add("Speaker","Play a test sound.","ic-speaker-check-card");
  if(!window.ICCamera?.ready())add("Camera","Test your camera.","ic-camera-check-card");
  if(!window.ICSetupSpeech?.ready()){
   const state=window.ICSetupSpeech?.state?.()||"checking";
   const guidance={checking:"Wait for the caption check.",downloadable:"Enable voice captions.",downloading:"Wait for voice captions to prepare.",unsupported:"Use a supported browser or device.",unavailable:"Use a supported browser or device."};
   add("Voice captions",guidance[state]||guidance.unavailable,"ic-speech-card");
  }
  return list;
 }
 function directTo(issue){
  const target=$(issue.target);if(!target)return;
  if(attentionTarget)attentionTarget.removeAttribute("data-setup-attention");
  clearTimeout(attentionTimer);attentionTarget=target;
  if(!target.matches("button,input,select,a,[tabindex]"))target.tabIndex=-1;
  target.dataset.setupAttention="true";
  target.focus({preventScroll:true});target.scrollIntoView({block:"center",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});
  attentionTimer=setTimeout(()=>target.removeAttribute("data-setup-attention"),1800);
 }
 function report(){
  const missing=issues();if(!missing.length)return true;
  syncReady();
  const detail=missing.length===1?missing[0].label+": "+missing[0].detail:"Missing: "+missing.map(x=>x.label).join(", ")+". Check the highlighted section.";
  window.ICNotify?.error("Complete your setup",detail);
  directTo(missing[0]);return false;
 }
 function syncReady(){
  const micReady=window.ICMicCheck?.ready()===true,speaker=window.ICSetupDevices?.speakerReady()===true,camera=window.ICCamera?.ready()===true,speech=window.ICSetupSpeech?.ready()===true;
  const state=window.ICSetupSpeech?.state?.()||"checking";
  const speechText={cloud:"Cloud speech: Ready",available:"Captions: Ready",checking:"Captions: Checking",downloadable:"Captions: Setup needed",downloading:"Captions: Preparing",unsupported:"Captions: Unavailable",unavailable:"Captions: Unavailable"}[state]||"Captions: Checking";
  tile(summaryTiles[0],micReady,micReady?"Mic ready":"Mic not tested");
  tile(summaryTiles[1],speaker,speaker?"Speaker tested":"Speaker check");
  tile(summaryTiles[2],camera,camera?"Camera ready":"Camera not tested");
  if(summaryTiles[3]){tile(summaryTiles[3],speech,speechText);summaryTiles[3].dataset.state=state;}
  for(const [id,ready] of [["mic-check-state",micReady],["speaker-check-state",speaker]]){const el=$(id);if(el){el.dataset.ready=String(ready);put(id,ready?"Tested":"Not tested");}}
  if(speaker&&/^(Play a test sound|Not tested|English voice ready|No local English voice)/i.test($("speaker-result")?.textContent||""))put("speaker-result","Playback test completed.");
  const speakerIcon=$("speaker-result")?.previousElementSibling;if(speakerIcon){speakerIcon.textContent=speaker?"check_circle":"volume_up";speakerIcon.classList.toggle("text-teal",speaker);speakerIcon.classList.toggle("text-ink-muted",!speaker);}
  const count=[micReady,speaker,camera,speech].filter(Boolean).length;
  const badge=$("audio-status-badge");if(badge){badge.dataset.ready=String(count===4);badge.lastElementChild.textContent=count+" of 4 ready";}
  const missing=issues(),busy=form.getAttribute("aria-busy")==="true";
  enter.disabled=busy;enter.setAttribute("aria-disabled",String(busy||missing.length>0));
  if(header)header.setAttribute("aria-disabled",String(busy||missing.length>0));
  const note=$("setup-ready-note");if(note)note.dataset.ready=String(!missing.length);
  put("setup-ready-note",missing.length?"Remaining: "+missing.map(x=>x.label).join(", ")+".":"All checks complete. Ready to enter.");
 }
 window.ICSetupReadiness={ready:()=>issues().length===0,report};
 enter.addEventListener("click",e=>{if(!report())e.preventDefault();});
 header?.addEventListener("click",e=>{e.preventDefault();if(form.getAttribute("aria-busy")==="true")return;if(report())form.requestSubmit(enter);});

 for(const id of ["speaker-result","device-status","camera-status"])new MutationObserver(syncReady).observe($(id),{childList:true,characterData:true,subtree:true});
 for(const event of ["ic:mic-test","ic:speaker-test","ic:speech-readiness","ic:voice-option","ic:camera-state"]){window.addEventListener(event,()=>{deviceState();syncReady();});}
 form.addEventListener("change",syncReady);
 new MutationObserver(syncReady).observe(form,{attributes:true,attributeFilter:["aria-busy"]});
 let interval=setInterval(()=>{if(document.hidden)return;const val=$("mic-level").value;document.querySelectorAll("#mic-bars span").forEach((b,i)=>{b.dataset.active=String(val>(i+1)*.025);});},150);
 window.addEventListener("pagehide",()=>clearInterval(interval),{once:true});
 // System-default devices are explicitly labeled; do not imply a specific hardware selection.
 refreshFocus();update();deviceState();syncReady();
})();
