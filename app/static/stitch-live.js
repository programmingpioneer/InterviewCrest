(() => {
 "use strict";
 const main=document.querySelector('main[data-guest]');if(!main)return;
 const $=id=>document.getElementById(id),put=(id,text)=>{const el=$(id);if(el&&el.textContent!==String(text))el.textContent=text;};
 const video=$("camera-preview"),cc=$("cc-toggle"),modal=$("end-modal"),end=$("guest-finish"),headEnd=$("header-end-btn");
 let pending=null,reviewTimer=null,lastCaptured=null,lastIndex=-1,previewWasVisible=false;
 // Keep the actual controls in the stage when fully visible. Pin below/above
 // the viewport when clipped, including short desktop before any scroll.
 // The measured slot preserves the original stage layout.
 const dock=main.querySelector(".ic-call-dock"),slot=main.querySelector(".ic-call-dock-anchor");
 let dockFrame=0;
 function placeDock(){
  dockFrame=0;if(!dock||!slot)return;
  const bounds=slot.getBoundingClientRect(),header=document.querySelector("header.ic-exact-header"),headerBottom=header?.getBoundingClientRect().bottom||0;
  if(bounds.width<=0||!dock.getClientRects().length)return;
  const pinned=bounds.top<headerBottom+4||bounds.bottom>innerHeight-8;
  if(pinned){
   const h=Math.ceil(dock.getBoundingClientRect().height);
   slot.style.minHeight=h+"px";dock.style.setProperty("--ic-dock-width",Math.min(bounds.width,innerWidth-16)+"px");
   dock.classList.add("ic-dock-pinned");document.body.classList.add("ic-dock-active");
   const reserve=Math.ceil(dock.getBoundingClientRect().height)+16;
   document.documentElement.style.setProperty("--ic-dock-reserve",reserve+"px");
  }else{
   dock.classList.remove("ic-dock-pinned");document.body.classList.remove("ic-dock-active");slot.style.removeProperty("min-height");document.documentElement.style.removeProperty("--ic-dock-reserve");
  }
 }
 function scheduleDock(){if(!dockFrame)dockFrame=requestAnimationFrame(placeDock);}
 if(dock&&slot){window.addEventListener("scroll",scheduleDock,{passive:true});window.addEventListener("resize",scheduleDock,{passive:true});if(typeof ResizeObserver!=="undefined"){const ro=new ResizeObserver(scheduleDock);ro.observe(dock);window.addEventListener("pagehide",()=>ro.disconnect(),{once:true});}scheduleDock();}

 function addSaved(index,q,a,skipped=false){
  if($("ic-transcript-saved").querySelector('[data-saved-index="'+index+'"]'))return;
  const card=document.createElement("article");card.className="ic-saved-card";card.dataset.savedIndex=String(index);
  const title=document.createElement("strong"),question=document.createElement("p"),answer=document.createElement("p");
  title.textContent="Q"+(index+1)+" / "+(skipped?"Time limit":"Answer saved");question.textContent=q;answer.textContent=a||"No spoken answer captured.";
  card.append(title,question,answer);$("ic-transcript-saved").append(card);
  const transcript=$("transcript-list");transcript.scrollTop=transcript.scrollHeight;
 }
 $("answer-form").addEventListener("submit",()=>{pending={q:$("question-text").textContent,a:$("answer").value.trim(),index:Number($("guest-progress").value)};},true);
 function refresh(){
  const count=Number($("guest-progress").value),total=Number($("guest-progress").max),speaking=main.dataset.speaking==="true",listening=main.dataset.listening==="true",muted=main.dataset.muted==="true",saving=main.dataset.saving==="true",active=main.dataset.callState==="active";
  if(lastIndex!==count){lastIndex=count;lastCaptured=null;}
  if(pending&&pending.a&&count>pending.index){addSaved(pending.index,pending.q,pending.a);pending=null;}
  const playback=main.dataset.playbackState,dictation=main.dataset.dictationState,hosted=!!window.ICCloudVoice?.usingHosted(),transcribing=hosted&&saving&&dictation==="stopping",recording=hosted&&main.dataset.hostedRecording==="true",waiting=main.dataset.waiting==="true",candidateSpeaking=listening&&!muted&&main.dataset.candidateSpeaking==="true";
  const callPhase=main.dataset.closing==="true"?"closing":main.dataset.recovering==="true"?"reconnecting":main.dataset.callStarting==="true"?"connecting":waiting?"preparing":!active?(main.dataset.callState==="paused"?"paused":"ready"):transcribing?"finalizing":saving?"saving":speaking?"speaking":playback==="starting"?"connecting":dictation==="stopping"?"finalizing":muted?"muted":listening?"listening":waiting?"preparing":["checking","starting"].includes(dictation)?"connecting":"standby";
  if(main.dataset.callPhase!==callPhase){main.dataset.callPhase=callPhase;$("ic-call-indicator").dataset.connected=String(active); }
  const states={closing:["Interview complete","Your answers are saved. Let us review your interview.","check_circle"],ready:["Ready","Start call when you are ready.","mic"],reconnecting:["Checking connection","Checking the saved interview. Your timer continues.","sync"],paused:["Call interrupted",$("call-status").textContent||"Resume when ready.","mic_off"],connecting:["Connecting audio","Connecting your local devices or voice.","mic"],saving:["Saving answer","Saving your response...","check_circle"],speaking:["AI speaking","Listen to the current question.","record_voice_over"],finalizing:["Finishing answer",transcribing?"Transcribing your spoken answer...":"Finalizing your captured speech...","hearing"],muted:["Microphone muted","Unmute to continue your answer.","mic_off"],listening:["Listening to you",$("dictation-status").textContent||"Speak when ready.","hearing"],preparing:["Preparing next",main.dataset.planPreparing==="true"?"Preparing your interview...":"Preparing your next question.","psychology"],standby:["Ready to continue",$("dictation-status").textContent||"Use the microphone to continue.","mic"]};
  const [label,detail,icon]=states[callPhase];
  put("ai-stage-badge-text",label);put("ai-stage-icon",icon);put("ai-orb-icon",icon);const instruction=$("ai-stage-status-text");if(instruction.textContent!==detail){instruction.textContent=detail;if(!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches){instruction.getAnimations?.().forEach(a=>a.cancel());instruction.animate?.([{opacity:.65,transform:"translateY(3px)"},{opacity:1,transform:"translateY(0)"}],{duration:280,easing:"ease-out"});}}
  put("voice-activity-label",speaking?"AI voice":candidateSpeaking?"Your voice":callPhase==="listening"?"Waiting for speech":"Audio idle");
  const phase=callPhase==="speaking"?"speaking":callPhase==="listening"?"listening":["saving","preparing","finalizing","connecting"].includes(callPhase)?"preparing":"";
  const currentTurn=active&&!!phase;const idle=$("ic-turn-idle");idle.hidden=currentTurn;if(!currentTurn)put("ic-turn-idle",label);
  for(const card of document.querySelectorAll("[data-room-state]")){
   const on=active&&card.dataset.roomState===phase;
   if(on){const heading=card.querySelector(".font-heading"),text=phase==="listening"?"Your turn":label;if(heading.textContent!==text)heading.textContent=text;}
   if(card.dataset.active===String(on))continue;
   card.dataset.active=String(on);card.classList.remove("bg-teal-soft/70","border-2","border-teal");card.classList.add("bg-canvas","border","border-border-hairline");
   const box=card.querySelector(".state-icon-box"),indicator=card.querySelector(".state-check");box.classList.remove("bg-teal","text-surface-white");box.classList.add("bg-surface-white","border","border-border-hairline","text-ink-muted");indicator.textContent=on?"check_circle":"radio_button_unchecked";indicator.classList.toggle("text-teal",on);card.setAttribute("aria-current",on?"true":"false");
  }
  const quest=$("question-text").textContent,number=main.dataset.closing==="true"?count:count+1;
  put("caption-question",quest);put("caption-prompt-label","Prompt / Q"+number);put("caption-question-number","Q"+number);
  put("ic-active-label",$("question-count").textContent+" / AI");put("ic-active-question",quest);
  put("caption-user-status",muted?"You / Muted":transcribing?"You / Transcribing":recording?"You / Recording":listening?"You / Listening":"You");
  const live=$("guest-captions").textContent; $("ic-caption-empty").hidden=!!live;
  put("caption-source-label",hosted?"EN / Hosted captions":"EN / Local captions");
  put("caption-stream-label",hosted?"Hosted":"Local");
  put("ic-caption-empty",transcribing?"Transcribing your spoken answer...":hosted?"Your spoken answer will appear after you finish speaking.":"Your spoken answer will appear here.");
  put("captions-status-pill",cc.getAttribute("aria-pressed")==="true"?(transcribing?"Transcribing":recording?"Recording":listening?hosted?"Listening":"Live":speaking?"AI speaking":"Ready"):"Off");
  put("signal-fillers",(live.match(/\b(?:um+|uh+|erm+)\b/gi)||[]).length+" detected");
  put("signal-clarity",listening?"Input active":"Not scored");
  put("signal-pace",lastCaptured&&lastCaptured.elapsedMs>=1000?Math.round(lastCaptured.text.trim().split(/\s+/).length*60000/lastCaptured.elapsedMs)+" wpm est.":"Not measured");
  put("cam-mic-badge",muted?"Mic muted":candidateSpeaking?"Speaking":listening?"Mic ready":"Mic off");
  const camOn=main.dataset.cameraReady==="true"&&!video.hidden;put("camera-live-state",callPhase==="closing"?"Camera released":camOn?"Camera ready":main.dataset.callStarting==="true"?"Connecting":"Not connected");const cameraNote=!camOn&&!$("camera-status").textContent.trim()?(callPhase==="closing"?"Camera released.":main.dataset.callStarting==="true"?"Connecting camera...":"Camera not connected. Retry camera to reconnect."):"";put("cam-preview-label",cameraNote);$("cam-preview-label").hidden=!cameraNote;
  put("transcript-count",count+" saved");put("answered-badge",(main.dataset.spokenCount??count)+" / "+total+" answered");
  const light=main.dataset.cameraLight;
  put("ic-glance-light",camOn?({dim:"Dim",bright:"Bright",backlit:"Backlit",moderate:"Balanced"}[light]||"Checking"):"Not measured");
  put("ic-glance-camera",callPhase==="closing"?"Released":camOn?"Ready":main.dataset.callStarting==="true"?"Connecting":"Not connected");
  put("ic-glance-pace",lastCaptured&&lastCaptured.elapsedMs>=1000?$("signal-pace").textContent:"Not measured");
  const completed=Number(main.dataset.spokenCount??count),progress=$("ic-transcript-progress");
  if(progress){progress.max=total;progress.value=Math.min(total,Math.max(0,completed));}
  if($("ic-transcript-empty"))$("ic-transcript-empty").hidden=count>0;
  const messages=["guest-message","dictation-status","playback-status","call-status"].map(id=>$(id).textContent.trim()).filter(Boolean);
  const closed=main.dataset.closing==="true"||main.dataset.sessionStatus==="submitted";
  const micProblem=!listening&&/microphone|speech recognition|voice input|no speech captured/i.test($("guest-message").textContent+" "+$("dictation-status").textContent)&&/retry|unavailable|denied|not ready|interrupted|no speech captured/i.test($("guest-message").textContent+" "+$("dictation-status").textContent);
  if($("retry-camera"))$("retry-camera").hidden=closed||camOn||main.dataset.recovering==="true"||main.dataset.callStarting==="true";
  if($("retry-mic"))$("retry-mic").hidden=closed||!micProblem||main.dataset.recovering==="true"||main.dataset.callStarting==="true";
  const issue=messages.find(t=>/unavailable|denied|failed|timed out|could not|error|check permission|retry/i.test(t));
  put("live-status-readout",callPhase==="closing"?detail:messages[0]&&$("guest-message").textContent.trim()?messages[0]:issue||detail);
  headEnd.disabled=end.disabled;
  const reviews=Number(main.dataset.reviewing||0);$("ic-review-sync").hidden=!reviews;put("ic-review-sync",reviews?reviews+" saved answer"+(reviews===1?"":"s")+" syncing AI feedback":"");
 }
 $("retry-camera")?.addEventListener("click",async()=>{const b=$("retry-camera");b.disabled=true;try{if(await window.ICCamera?.ensure()&&main.dataset.callState==="paused")$("call-start").focus();}finally{b.disabled=false;refresh();}});
 $("retry-mic")?.addEventListener("click",async()=>{const b=$("retry-mic");b.disabled=true;try{if(main.dataset.callState!=="active"){$("call-start").click();}else if(window.ICCloudVoice?.usingHosted()){await window.ICCloudVoice.retryMic();}else{const state=await window.ICLocalSpeech?.ensure(text=>{$("call-status").textContent=text;});if(state==="available"&&!$("dictate-answer").disabled){$("guest-message").textContent="";$("dictate-answer").click();}else $("guest-message").textContent="Microphone needs on-device English recognition. Retry when ready.";}}finally{b.disabled=false;refresh();}});
 cc.addEventListener("click",()=>{const on=cc.getAttribute("aria-pressed")==="true";cc.setAttribute("aria-pressed",String(!on));$("captions-bar").hidden=on;$("captions-hidden-msg").hidden=!on;refresh();});

 function openModal(){
  if(end.disabled)return;
  const empty=Number(main.dataset.spokenCount||0)===0;
  put("end-modal-title",empty?"Cancel this interview?":"End interview now?");
  $("end-modal-title").nextElementSibling.textContent=empty
    ?"No spoken answer has been saved. This interview will be discarded without a report or history entry."
    :"Submitted answers stay saved. Any current unsent response will be discarded.";
  end.textContent=empty?"Cancel interview":"End & View Feedback";
  modal.hidden=false;headEnd.setAttribute("aria-expanded","true");$("resume-interview-btn").focus();
 }
 function closeModal(){if(end.disabled)return;modal.hidden=true;headEnd.setAttribute("aria-expanded","false");headEnd.focus();}
 headEnd.addEventListener("click",openModal);$("resume-interview-btn").addEventListener("click",closeModal);
 modal.addEventListener("click",e=>{if(e.target===modal)closeModal();});
 modal.addEventListener("keydown",e=>{if(e.key==="Escape"){e.preventDefault();closeModal();}else if(e.key==="Tab"){const buttons=[...modal.querySelectorAll("button:not([disabled])")];if(!buttons.length)return;const first=buttons[0],last=buttons.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}});
 end.addEventListener("click",()=>{main.dataset.endConfirmed="true";},true);
 const observer=new MutationObserver(refresh);
 observer.observe(main,{attributes:true,attributeFilter:["data-speaking","data-listening","data-closing","data-candidate-speaking","data-hosted-recording","data-recovering","data-call-starting","data-camera-ready","data-camera-light","data-playback-state","data-dictation-state","data-quiet-window-ms","data-muted","data-call-state","data-saving","data-reviewing","data-waiting","data-plan-preparing","data-spoken-count"]});
 for(const id of ["question-text","question-count","guest-captions","guest-progress","guest-finish","camera-preview","ic-camera-tip","call-status","playback-status","dictation-status","guest-message","camera-status"]) observer.observe($(id),{attributes:true,childList:true,characterData:true,subtree:true});
 function pollReview(){clearTimeout(reviewTimer);if(Number(main.dataset.reviewing||0)>0&&main.dataset.sessionStatus!=="submitted"){reviewTimer=setTimeout(async()=>{try{const r=await fetch("/api/v1/guest-interviews/"+main.dataset.guest,{cache:"no-store"});if(r.ok)main.dataset.reviewing=String((await r.json()).reviewing||0);}catch{}pollReview();},2500);}}
 window.addEventListener("ic:room-state",()=>{refresh();pollReview();});
 window.addEventListener("ic:camera-state",refresh);
 window.addEventListener("ic:answer-saved",refresh);
 window.addEventListener("ic:turn-skipped",e=>{addSaved(e.detail.index,e.detail.question,"No spoken answer captured.",true);pending=null;refresh();});
 window.addEventListener("ic:live-caption",()=>queueMicrotask(refresh));
 window.addEventListener("ic:voice-captured",e=>{lastCaptured=e.detail;refresh();});
 window.addEventListener("ic:dictation-complete",e=>{lastCaptured=e.detail;refresh();});
 // Render the real silence deadline published by the unchanged recognition engine.
 const ticker=setInterval(()=>{if(document.hidden)return;const deadline=Number(main.dataset.quietUntil||0),limit=Number(main.dataset.quietWindowMs||3000)/1000,quiet=deadline>0?Math.max(0,Math.min(limit,limit-(deadline-performance.now())/1000)):0;put("pause-timer-text","Pause timer: "+quiet.toFixed(1)+"s / "+limit.toFixed(1)+"s");$("pause-timer-fill").style.width=(quiet/limit*100)+"%";put("speech-detected-text",quiet>0?"Silence detected":main.dataset.listening==="true"?main.dataset.candidateSpeaking==="true"?"Speech detected":$("guest-captions").textContent?"Speech captured":"Listening for speech":"Waiting for speech");put("caption-answer-time",$("turn-timer").textContent==="--:--"?"":$("turn-timer").textContent+" left");},100);
 window.addEventListener("pagehide",()=>{clearInterval(ticker);clearTimeout(reviewTimer);},{once:true});
 refresh();
})();
