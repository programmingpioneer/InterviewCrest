(() => {
 "use strict";
 const get=id=>document.getElementById(id),form=get("guest-setup");
 if(!form)return;
 const summary=get("guest-selection"),detail=get("guest-detail"),voice=get("voice-select"),readout=get("speed-readout");
 const button=get("check-speaker"),preview=get("btn-preview-voice"),result=get("speaker-result"),voiceStatus=get("voice-preview-status"),voiceNote=get("voice-selection-note"),turns=window.icVoiceTurns,synth=window.speechSynthesis;
 const mic=get("mic-toggle"),cam=get("camera-toggle"),micBadge=get("mic-badge"),camBadge=get("cam-badge"),db=get("mic-db-label");
 const rates=[.85,1,1.15,1.25];let rate=1,lease=null,active=null,activeButton=null,timer=0,speakerTested=false;
 function speakerChecked(on){speakerTested=on;button.dataset.tested=String(on);window.dispatchEvent(new Event('ic:speaker-test'));}
 window.ICSetupDevices={speakerReady:()=>speakerTested};
 let prefs={};try{prefs=JSON.parse(sessionStorage.getItem("ic:guest-audio")||(window.ICCookieConsent?.allowsPreferences()?localStorage.getItem("ic:guest-audio"):null)||"{}")}catch{}
 if(rates.includes(Number(prefs.rate)))rate=Number(prefs.rate);
 let liveVoice=typeof prefs.voice==='string'?prefs.voice:'';
 let committedVoice=!!liveVoice;
 let studioVoices=[],hostedVoices=[],studioPlayback=null,studioAbort=null,avatar="neutral",selectedVoiceName="Interviewer";



 const label=select=>select.selectedOptions[0]?.textContent.trim()||"";
 const role=form.elements.role, search=get("guest-role-search"), searchStatus=get("guest-role-search-status");
 if(search&&role){
  const list=get("guest-role-results");
  const all=[...role.options].filter(o=>o.value).map(o=>({id:o.value,name:o.textContent.trim(),slug:o.dataset.roleSlug||""}));
  const generic=all.find(o=>o.slug==="general-hr"||o.name==="General Interview");
  const customField=get("custom-role"),contextWrap=get("custom-interview-context"),context=get("interview-context");
  const canCustom=!!(generic&&customField&&!form.elements.article?.value);
  const cleanTitle=value=>String(value||"").trim().replace(/\s+/g," ").slice(0,100);
  const validTitle=value=>value.length>=2&&value.length<=100&&/[\p{L}\p{N}]/u.test(value);
  const relatedTitles=[
   [/\b(?:doctor|physician|medical|surgeon|clinical|nurse)\b/i,["Doctor","General Physician","Medical Officer","Registered Nurse"]],
   [/\b(?:teacher|educator|school|lecturer|principal)\b/i,["Teacher","School Principal","Lecturer","Teaching Assistant"]],
   [/\b(?:analyst|analytics|data|statistics)\b/i,["Data Analyst","Data Scientist","Business Analyst","Statistician"]],
   [/\b(?:software|developer|programmer|engineer|backend|frontend)\b/i,["Software Engineer","Backend Developer","Frontend Developer","Full Stack Developer"]],
   [/\b(?:marketing|sales|brand|advertising)\b/i,["Marketing Manager","Digital Marketing Specialist","Sales Executive","Brand Manager"]],
   [/\b(?:finance|financial|accountant|accounting)\b/i,["Financial Analyst","Accountant","Auditor","Finance Manager"]],
   [/\b(?:design|designer|ux|ui)\b/i,["UX Designer","UI Designer","Product Designer","Graphic Designer"]],
   [/\b(?:law|lawyer|legal|attorney)\b/i,["Lawyer","Legal Counsel","Paralegal"]],
   [/\b(?:hr|recruit|human resources|talent)\b/i,["HR Manager","Recruiter","Talent Acquisition Specialist"]],
   [/\b(?:mechanic|electrician|technician|trade)\b/i,["Electrician","Maintenance Technician","Mechanic"]]
  ];
  const count=get("custom-context-count");
  function updateContext(){
   if(count)count.textContent=(context?.value.length||0)+" / 400";
   if(context){
    const index=relatedTitles.findIndex(([pattern])=>pattern.test(customField?.value||""));
    const examples=["Patient communication and clinical scenarios.","Lesson planning and classroom management.","Data quality and analytical reasoning.","Debugging and system design.","Campaign planning and customer research.","Financial analysis and reporting.","Design decisions and user research.","Legal research and client communication.","Recruitment and workplace communication.","Safety, maintenance and troubleshooting."];
    context.placeholder="e.g. "+(examples[index]||"Relevant responsibilities, skills or scenarios.");
   }
  }
  let matches=[],active=-1,blurTimer=null;
  function setActive(index){
   active=index;const items=[...list.querySelectorAll("[role=option]")];
   items.forEach((item,i)=>item.setAttribute("aria-selected",String(i===index)));
   if(index>=0&&items[index]){search.setAttribute("aria-activedescendant",items[index].id);items[index].scrollIntoView({block:"nearest"});}
   else search.removeAttribute("aria-activedescendant");
  }
  function close(){clearTimeout(blurTimer);blurTimer=null;list.hidden=true;search.setAttribute("aria-expanded","false");setActive(-1);}
  function clearCustom(){
   if(customField)customField.value="";
   if(context)context.value="";
   if(contextWrap)contextWrap.hidden=true;updateContext();
  }
  function sync(){
   const selected=all.find(o=>o.id===role.value);
   const custom=canCustom&&selected?.id===generic.id&&validTitle(customField.value)?customField.value:"";
   if(!custom)clearCustom();else if(contextWrap)contextWrap.hidden=false;updateContext();
   if(selected){search.value=custom||selected.name;search.setCustomValidity("");searchStatus.textContent=custom?"Selected: "+custom:"";close();}
   else search.setCustomValidity("Choose a job title from the suggestions.");
  }
  function select(item){
   if(!item)return;
   if(item.custom){if(customField.value!==item.name&&context)context.value="";customField.value=item.name;}
   else clearCustom();
   role.value=item.id;role.dispatchEvent(new Event("change",{bubbles:true}));sync();
  }
  function render(showAll=false){
   const title=cleanTitle(search.value),query=showAll?[]:title.toLowerCase().split(/\s+/).filter(Boolean);
   matches=all.filter(o=>query.every(word=>o.name.toLowerCase().includes(word)));
   if(canCustom&&!showAll&&validTitle(title)){
    const exact=all.find(o=>o.name.toLowerCase()===title.toLowerCase());
    const first=exact||{id:generic.id,name:title,custom:true};
    const alternatives=relatedTitles.find(([pattern])=>pattern.test(title))?.[1]||[];
    const suggested=alternatives.map(name=>all.find(o=>o.name.toLowerCase()===name.toLowerCase())||{id:generic.id,name,custom:true});
    const seen=new Set();matches=[first,...matches,...suggested].filter(item=>{const name=item.name.toLowerCase();if(seen.has(name))return false;seen.add(name);return true;}).slice(0,8);
   }
   list.replaceChildren();setActive(-1);
   for(const [i,item] of matches.entries()){
    const option=document.createElement("button");option.type="button";option.id="ic-role-option-"+i;option.setAttribute("role","option");option.setAttribute("aria-selected","false");
    if(item.custom)option.classList.add("ic-custom-role-option");option.textContent=item.name;
    option.addEventListener("pointerdown",e=>e.preventDefault());option.addEventListener("click",()=>select(item));list.append(option);
   }
   if(!matches.length){const empty=document.createElement("div");empty.className="ic-role-empty";empty.textContent=canCustom?"Enter a job title (at least two characters).":"No matching job titles.";list.append(empty);}
   searchStatus.textContent=matches.length?"":canCustom?"Enter your own job title.":"Try a different job title.";
   list.hidden=false;search.setAttribute("aria-expanded","true");
  }
  search.addEventListener("focus",()=>{clearTimeout(blurTimer);blurTimer=null;render(!!role.value);});
  search.addEventListener("input",()=>{clearCustom();role.value="";role.dispatchEvent(new Event("change",{bubbles:true}));sync();render();});
  search.addEventListener("keydown",e=>{
   if(e.key==="Escape"){close();return;}
   if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();if(list.hidden)render();if(matches.length)setActive((active+(e.key==="ArrowDown"?1:-1)+matches.length)%matches.length);}
   if(e.key==="Enter"&&!list.hidden){e.preventDefault();if(matches.length)select(matches[active>=0?active:0]);}
  });
  search.addEventListener("blur",()=>{clearTimeout(blurTimer);blurTimer=setTimeout(close,100);});
  document.addEventListener("pointerdown",e=>{if(!e.target.closest(".ic-role-search-wrap"))close();});
  form.querySelectorAll("[data-role-pick]").forEach(b=>b.addEventListener("click",clearCustom,true));
  document.querySelectorAll("[data-footer-role]").forEach(b=>b.addEventListener("click",clearCustom,true));
  role.addEventListener("change",sync);
  if(context)context.addEventListener("input",()=>{updateContext();context.dispatchEvent(new Event("change",{bubbles:true}));});
  const retry=cleanTitle(new URLSearchParams(location.search).get("custom_role"));
  if(canCustom&&validTitle(retry))select({id:generic.id,name:retry,custom:true});else sync();
 }

 const setLabel=(b,text)=>{(b.querySelector("[data-device-label]")||b.querySelector("span")||b).textContent=text;};
 function save(){try{sessionStorage.setItem("ic:guest-audio",JSON.stringify({voice:liveVoice,rate:String(rate),avatar,voiceName:selectedVoiceName}));sessionStorage.removeItem("ic:voice-choice");}catch{}}
 function update(){
  summary.textContent=form.elements.role.value?(form.elements.custom_role?.value||label(form.elements.role)):"Select a job title";
  const focus=form.querySelector('.style-btn[aria-pressed="true"]')?.dataset.style||label(form.elements.focus);
  detail.textContent=[form.querySelector('input[name="level"]:checked')?.parentElement.textContent.trim(),focus,"English",rate.toFixed(2).replace(/0$/,"")+"x",(Number(form.elements.duration_seconds?.value||60)/60)+" min answer time"].filter(Boolean).join(" \u00b7 ");

 }
 function setFocus(value){
  form.elements.focus.value=value;
  form.querySelectorAll(".style-btn").forEach(b=>{const on=b.dataset.focusValue===value;b.setAttribute("aria-pressed",String(on));const badge=b.querySelector(".style-badge");if(badge){badge.hidden=!on;badge.classList.toggle("hidden",!on);}});
  update();
 }
 form.querySelectorAll(".style-btn").forEach(b=>b.addEventListener("click",()=>{setFocus(b.dataset.focusValue);form.elements.focus.dispatchEvent(new Event("change",{bubbles:true}));}));
 function setRate(value){
  if(!rates.includes(value))return;rate=value;
  form.querySelectorAll(".speed-btn").forEach(b=>{const on=parseFloat(b.dataset.speed)===rate;b.setAttribute("aria-pressed",String(on));if(on)readout.textContent=b.dataset.label;});
  save();update();
 }
 form.querySelectorAll(".speed-btn").forEach(b=>b.addEventListener("click",()=>setRate(parseFloat(b.dataset.speed))));
 form.addEventListener("change",update);setFocus(form.elements.focus.value);setRate(rate);
 function setBadge(b,on,text){b.textContent=text;b.classList.toggle("ic-device-active",on);}
 function devices(){const m=mic.getAttribute("aria-pressed")==="true",c=cam.getAttribute("aria-pressed")==="true";setBadge(micBadge,m,m?"MIC ON":"MIC OFF");setBadge(camBadge,c,c?"CAM ON":"CAM OFF");db.textContent=m?"LISTENING":"IDLE";}
 new MutationObserver(devices).observe(mic,{attributes:true,attributeFilter:["aria-pressed"]});new MutationObserver(devices).observe(cam,{attributes:true,attributeFilter:["aria-pressed"]});devices();
 const menu=get("mobile-menu"),toggle=get("mobile-menu-btn");if(menu&&toggle){toggle.addEventListener("click",()=>{menu.hidden=!menu.hidden;toggle.setAttribute("aria-expanded",String(!menu.hidden));});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){menu.hidden=true;toggle.setAttribute("aria-expanded","false");toggle.focus();}});}
 const permissionNote=get("ic-device-permission-note"), permissionStates={};
 function showPermissions(){
  if(!permissionNote)return;
  const blocked=["microphone","camera"].filter(name=>permissionStates[name]?.state==="denied");
  const panel=permissionNote.closest(".ic-device-permissions");
  panel.dataset.blocked=String(blocked.length>0);
  if(blocked.length){
   permissionNote.textContent=(blocked.length===2?"Microphone and camera are blocked.":blocked[0]==="microphone"?"Microphone is blocked.":"Camera is blocked.")+" Open Device help to enable access.";

  }else if(permissionStates.microphone?.state==="granted"&&permissionStates.camera?.state==="granted"){
   permissionNote.textContent="Device permissions allowed.";
  }else permissionNote.textContent="Allow microphone and camera when prompted.";
 }
 async function checkPermissions(){
  if(!permissionNote||!navigator.permissions?.query)return;
  for(const name of ["microphone","camera"]){
   try{const status=await navigator.permissions.query({name});if(permissionStates[name])permissionStates[name].onchange=null;permissionStates[name]=status;status.onchange=showPermissions;}catch{}
  }
  showPermissions();
 }
 checkPermissions();window.addEventListener("focus",checkPermissions);document.addEventListener("visibilitychange",()=>{if(!document.hidden)checkPermissions();});
 let voices=[],speakerAudio=null;
 const Audio=window.AudioContext||window.webkitAudioContext;
 const key=v=>v.voiceURI||v.name;
 function voiceLabel(v){
  if(v.cloud)return v.name;
  if(v.studio)return window.ICAvatar?.voiceName(key(v),v.name)||v.name;
  const name=String(v.name||"English voice").replace(/^(Microsoft|Google|Apple)\s+/i,"").replace(/\s*-\s*English(?:\s*\([^)]*\))?$/i,"").replace(/\s+English(?:\s*\([^)]*\))?$/i,"").trim()||"English voice";
  const region=String(v.lang||"").replace(/_/g,"-").split("-")[1];return name+(region?" ("+region.toUpperCase()+")":"");
 }
 // SpeechSynthesis exposes no gender field. Classify verified Windows names only, never infer unknown names.
 function voiceGroup(v){const identity=v.studio||v.cloud?v.avatar:window.ICAvatar?.avatarFor(v.name);return identity==="alex"?"Male":identity==="maya"?"Female":"Other voices";}
 function syncAvatar(){
  const selected=voices.find(v=>key(v)===liveVoice),known=selected&&(selected.avatar||window.ICAvatar?.avatarFor(selected.name));
  avatar=known||"neutral";
  selectedVoiceName=selected?window.ICAvatar?.voiceName(key(selected),selected.name)||selected.name:"Interviewer";
  window.ICAvatar?.setIdentity(avatar,selectedVoiceName);
  const description=get("ic-interviewer-voice-description");
  if(description)description.textContent=selected?(known?"Selected voice / "+voiceGroup(selected)+" interviewer":"Selected voice / device voice, avatar style unclassified"):"Select a voice to preview your interviewer.";
 }
 function selectionNote(){if(!voiceNote)return;voiceNote.textContent=voices.some(v=>key(v)===liveVoice)?"Same voice throughout your interview. 1x is recommended for clarity.":voices.length?"Select an available voice to continue.":"No English voice was detected. Check device speech settings or choose another available voice.";}
 function refresh(){
  try{voices=window.SpeechSynthesisUtterance?synth.getVoices().filter(v=>v.localService===true&&/^en(?:[-_]|$)/i.test(v.lang)):[];}catch{voices=[];}
  voices=[...hostedVoices,...studioVoices,...voices];
  const chosen=voices.find(v=>key(v)===liveVoice)||(!liveVoice?(voices.find(v=>v.default)||voices[0]):null);if(chosen)liveVoice=key(chosen);
  voice.replaceChildren();if(!chosen){const o=new Option(voices.length?"Select a voice":"No local English voice","");o.disabled=true;voice.append(o);}
  for(const groupName of ["Male","Female","Other voices"]){const members=voices.filter(v=>voiceGroup(v)===groupName);if(!members.length)continue;const group=document.createElement('optgroup');group.label=groupName;for(const v of members){const option=new Option(voiceLabel(v),key(v));option.title=v.name;group.append(option);}voice.append(group);}
  voice.value=chosen?liveVoice:"";voice.disabled=!voices.length;preview.disabled=!chosen;button.disabled=!chosen&&!Audio;
  if(!chosen&&!active)result.textContent=voices.length?'Select an available interviewer voice.':'No local English voice. You can still test the speaker.';else if(chosen&&!active&&/^(No local English voice|Select an available)/.test(result.textContent))result.textContent='English voice ready. Tap Test speaker.';
  selectionNote();syncAvatar();save();window.dispatchEvent(new Event('ic:voice-option'));
 }
 window.icLiveVoicePreference=()=>voices.some(v=>key(v)===liveVoice)?{voice:liveVoice,rate:String(rate),avatar,voiceName:selectedVoiceName}:null;
 function showPlayback(message,b){if(b)b.setAttribute("aria-busy",String(/^Preparing|^Requesting/.test(message)));if(b===preview&&voiceStatus){voiceStatus.hidden=false;voiceStatus.textContent=message;}else result.textContent=message;}
 function stop(message,cancel=false){
  if(/^(Sample|Test tone) finished\./.test(message))speakerChecked(true);
  const owned=lease,b=activeButton;lease=null;active=null;activeButton=null;clearTimeout(timer);
  if(cancel){try{synth?.cancel()}catch{}}
  studioAbort?.abort();studioAbort=null;studioPlayback?.stop();studioPlayback=null;window.ICAvatar?.stop();
  const ctx=speakerAudio;speakerAudio=null;if(ctx)ctx.close().catch(()=>{});
  turns?.release(owned);if(b){setLabel(b,b===preview?"Preview":"Test speaker");b.setAttribute('aria-pressed','false');}showPlayback(message,b);
 }
 if(!turns)return;
 refresh();synth?.addEventListener?.("voiceschanged",refresh);window.addEventListener("focus",refresh);
 window.ICCloudVoice?.capabilities().then(caps=>{
  if(caps.tts_ready){hostedVoices=caps.voices.map(v=>({voiceURI:"cloud:"+v.id,name:v.label,cloud:true,avatar:v.avatar_id,lang:"en-US"}));}
  if(!committedVoice&&hostedVoices.length&&!active)liveVoice=hostedVoices[0].voiceURI;
  refresh();
 });
 if(window.ICStudioVoice){
  window.ICStudioVoice.catalog().then(rows=>{
   studioVoices=rows.map(v=>({voiceURI:v.id,name:v.name,studio:true,gender:v.gender,avatar:v.avatar,lang:"en-US"}));
   if(!committedVoice&&studioVoices.length&&!active)liveVoice=studioVoices[0].voiceURI;
   refresh();
  });
 }


 voice.addEventListener('change',()=>{
  speakerChecked(false);if(active)stop('Preview stopped.',true);const chosen=voices.find(v=>key(v)===voice.value);if(!chosen){refresh();return;}
  committedVoice=true;liveVoice=key(chosen);preview.disabled=false;selectionNote();syncAvatar();if(voiceStatus){voiceStatus.hidden=true;voiceStatus.textContent='';}save();
 });
 function sample(b){
  if(active){stop(b===preview?'Preview stopped.':'Speaker test stopped.',true);return;}
  const selected=voices.find(v=>key(v)===liveVoice);if(selected)committedVoice=true;if(!selected){showPlayback("No local English voice available.",b);return;}
  speakerChecked(false);lease=turns.acquire("playback");if(!lease){showPlayback("Stop the current audio test first.",b);return;}
  if(selected.cloud&&window.ICCloudVoice){
   const token={};active=token;activeButton=b;setLabel(b,"Stop");b.setAttribute("aria-pressed","true");showPlayback("Preparing hosted voice preview...",b);
   studioPlayback=window.ICCloudVoice.preview(liveVoice,rate,{start:()=>showPlayback("Playing voice preview...",b),
      end:()=>{if(active===token)stop("Sample finished. If silent, check volume and retry.");},
      error:()=>{if(active===token)stop("Hosted voice preview unavailable. Retry or select a browser voice.",true);}});
   timer=setTimeout(()=>{if(active===token)stop("Voice preview timed out. Retry.",true)},15000);
   studioPlayback.begin();return;
  }
  if(selected.studio&&window.ICStudioVoice){
   const token={};active=token;activeButton=b;setLabel(b,"Stop");b.setAttribute("aria-pressed","true");showPlayback("Preparing voice preview...",b);
   const abort=new AbortController();studioAbort=abort;
   timer=setTimeout(()=>{if(active===token)stop("Voice preview timed out. Check your connection or audio settings and retry.",true)},15000);
   window.ICStudioVoice.request("/api/v1/studio-voice/preview",{voice:liveVoice,rate:String(rate)},abort.signal).then(data=>{
    if(active!==token||abort.signal.aborted)return;
    studioPlayback=window.ICStudioVoice.playback(data,{start:()=>showPlayback("Playing voice preview...",b),end:()=>{if(active===token)stop("Sample finished. If silent, check volume and retry.")},error:()=>{if(active===token)stop("Voice playback unavailable. Check media volume and retry the voice preview.",true)}});
    studioPlayback.begin();
   }).catch(()=>{if(active===token)stop("Studio voice temporarily unavailable. Try again.",true)});
   return;
  }
  let u;try{u=new SpeechSynthesisUtterance("Welcome to your interview. Can you hear me clearly?");u.voice=selected;u.lang=selected.lang.replace(/_/g,"-");u.rate=rate;u.volume=.9;}catch{turns.release(lease);lease=null;showPlayback('Playback unavailable. Choose an available English voice and retry.',b);return;}
  active=u;activeButton=b;setLabel(b,"Stop");b.setAttribute('aria-pressed','true');showPlayback("Playing test audio...",b);u.onstart=()=>window.ICAvatar?.browserStart();u.onboundary=e=>window.ICAvatar?.boundary(u.text,e.charIndex);u.onend=()=>{if(active===u)stop("Sample finished. If silent, check volume and retry.");};u.onerror=()=>{if(active===u){stop("Voice playback unavailable. Check device voice settings.",true);if(b===button&&Audio)testTone();}};timer=setTimeout(()=>{if(active===u)stop("Speaker test timed out. Check media volume and retry.",true)},15000);
  try{synth.speak(u)}catch{stop("Playback unavailable. Check your device voice settings and retry.",true);}
 }
 async function testSpeaker(){
  if(active){stop("Speaker test stopped.",true);return;}
  refresh();
  if(window.icLiveVoicePreference()){sample(button);return;}
  if(!Audio){result.textContent="Speaker playback unavailable. Check media volume and browser audio support.";return;}
  await testTone();
 }
 async function testTone(){
  speakerChecked(false);lease=turns.acquire("playback");if(!lease){result.textContent="Stop the microphone test first.";return;}
  const owned=lease;active={};activeButton=button;setLabel(button,"Stop test");result.textContent="Playing a short test tone...";
  timer=setTimeout(()=>{if(lease===owned)stop("Speaker test timed out. Check media volume and try again.",true)},8000);
  try{
   const ctx=new Audio();speakerAudio=ctx;await ctx.resume();
   if(lease!==owned||!turns.owns(owned))return;
   const osc=ctx.createOscillator(),gain=ctx.createGain(),now=ctx.currentTime;
   osc.type="sine";osc.frequency.value=660;gain.gain.setValueAtTime(0,now);gain.gain.linearRampToValueAtTime(.22,now+.035);gain.gain.setValueAtTime(.22,now+.65);gain.gain.linearRampToValueAtTime(0,now+.8);
   osc.connect(gain);gain.connect(ctx.destination);
   osc.onended=()=>{if(lease===owned)stop("Test tone finished. If silent, check volume and retry.");};
   osc.start(now);osc.stop(now+.81);
  }catch{if(lease===owned)stop("Speaker test unavailable. Check media volume and browser audio permissions.",true);}
 }
 button.addEventListener("click",testSpeaker);preview.addEventListener("click",()=>sample(preview));
 const speechNote=get("ic-speech-readiness"),speechEnable=get("ic-speech-enable"),speechCard=get("ic-speech-card"),speechBadge=get("ic-speech-state"),speechHelp=get("ic-speech-help"),speechRecheck=get("ic-speech-recheck");
 const speechLabels={cloud:["Ready","Speech input: Cloud transcription ready. Audio upload requires your consent in the interview."],checking:["Checking","Checking voice captions..."],available:["Ready","Voice captions ready. Your speech is processed on this device."],downloadable:["Setup needed","Enable voice captions once to continue."],downloading:["Preparing","Preparing voice captions. Please wait."],unsupported:["Unavailable","This browser does not support local voice captions. Try a supported browser or device."],unavailable:["Unavailable","Voice captions are unavailable on this device. Try a supported browser or device."]};
 let speechState="checking",speechBusy=false;
 function showSpeech(state){
  speechState=Object.hasOwn(speechLabels,state)?state:"unavailable";
  const [badge,caption]=speechLabels[speechState];
  if(speechCard)speechCard.dataset.state=speechState;
  if(speechBadge)speechBadge.textContent=badge;
  if(speechNote)speechNote.textContent=caption;
  if(speechEnable){speechEnable.hidden=speechState!=="downloadable";speechEnable.disabled=speechBusy;}
  if(speechHelp)speechHelp.hidden=!["unsupported","unavailable","downloadable"].includes(speechState);
  if(speechRecheck){speechRecheck.hidden=speechState!=="unavailable";speechRecheck.disabled=speechBusy;}
  window.dispatchEvent(new Event("ic:speech-readiness"));
 }
 window.ICSetupSpeech={ready:()=>speechState==="available"||speechState==="cloud",state:()=>speechState,refresh:showSpeech};
 async function checkSpeech(install=false,refreshCloud=false){
  if(speechBusy)return;speechBusy=true;showSpeech(install?"downloading":"checking");
  const cloud=await window.ICCloudVoice?.capabilities(refreshCloud);
  if(cloud?.stt_ready&&window.ICCloudVoice.setupReady()){
    speechBusy=false;showSpeech("cloud");
    if(cloud.tts_provider==="browser"&&speechNote)speechNote.textContent+=" Interviewer voice uses your browser.";
    return;
  }
  const result=window.ICLocalSpeech?await (install?window.ICLocalSpeech.ensure():window.ICLocalSpeech.status()).catch(()=>"unavailable"):"unsupported";
  speechBusy=false;showSpeech(result);
  if(cloud?.enabled&&result==="unsupported"&&speechRecheck){speechRecheck.hidden=false;speechRecheck.textContent="Retry speech setup";}
 }
 if((window.ICLocalSpeech||window.ICCloudVoice)&&speechNote){checkSpeech();speechEnable?.addEventListener("click",()=>checkSpeech(true));speechRecheck?.addEventListener("click",()=>checkSpeech(false,true));}
 else showSpeech("unsupported");
 window.addEventListener("ic:voice-suspend",()=>{if(active)stop("Preview stopped.",true)});window.addEventListener("pagehide",()=>{if(active)stop("Preview stopped.",true)});form.addEventListener("submit",()=>{if(active)stop("Preview stopped.",true);save();},true);
})();
