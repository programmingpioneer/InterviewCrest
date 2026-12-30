/* Optional local call presentation; persisted interview lifecycle is independent. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),start=document.querySelector("#call-start");
 const end=document.querySelector("#call-end"),timer=document.querySelector("#timer");
 const notice=document.querySelector("#call-status"),answer=document.querySelector("#answer");
 const main=document.querySelector("#main"),leave=document.querySelector("#leave-studio");
 const timed=main.dataset.timed==="true";
 let state="ready",elapsed=0,since=null,tick=null;
 const terminal=()=>["submitted","evaluating","completed","evaluation_failed"].includes(main.dataset.sessionStatus);
 function time(){
  if(timed)return;
  const seconds=Math.floor((elapsed+(since===null?0:performance.now()-since))/1000);
  timer.textContent=[Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,"0")).join(":");
 }
 function freeze(){if(since!==null){elapsed+=performance.now()-since;since=null;}clearInterval(tick);tick=null;time();}
 function render(message){
  stage.dataset.callState=state;
  document.querySelector("#mute").hidden=state!=="active";
  document.querySelector("#send-turn").hidden=state!=="active";
  start.textContent=state==="active"?"Pause call":state==="paused"?"Resume call":"Start call";
  start.disabled=terminal()||state==="completed"||main.dataset.waiting==="true"||main.dataset.recovering==="true";
  end.disabled=!["active","paused"].includes(state);
  notice.textContent=message;
 }
 function pause(message){
  if(state!=="active")return;
  freeze();state="paused";window.icSetCallPaused(true);render(message);
 }
 function complete(){
  if(state==="completed")return;
  freeze();state="completed";window.icSetCallPaused(true);
  render("Interview submitted. Your saved answers are ready for review.");
 }
 start.addEventListener("click",async()=>{
  if(terminal()||document.hidden||main.dataset.waiting==="true"||main.dataset.recovering==="true")return;
  window.ICCloudVoice?.unlock();
  if(state==="active"){if(!timed)pause("Call paused. You can still type or review your answer.");return;}
  if(timed){start.disabled=true;stage.dataset.callStarting="true";try{if(main.dataset.cameraRequired&&!await window.ICCamera?.ensure()){notice.textContent="Allow camera access in your browser, then retry Start call.";return;}if(!await window.icBeginTimedCall?.())return;}finally{stage.dataset.callStarting="false";start.disabled=terminal()||main.dataset.recovering==="true";}}
  if(main.dataset.recovering==="true"||terminal())return;
  if(state==="ready"||state==="ended")elapsed=0;
  since=performance.now();state="active";window.icSetCallPaused(false);
  time();tick=setInterval(time,1000);
  render(timed?"Voice-only timed call. Speak naturally; silence or the answer timer submits captured speech.":"Hands-free call. After you speak, 3 seconds of silence sends your answer. Pause to stop listening.");
  if(timed){window.dispatchEvent(new Event("ic:room-state"));window.dispatchEvent(new Event("ic:call-active"));}
 });
 end.addEventListener("click",()=>{
  if(!["active","paused"].includes(state))return;
  freeze();state="ended";window.icSetCallPaused(true);
  render(timed?"Voice call ended. Saved interview remains available; resume voice when ready.":"Voice call ended. Saved interview remains available; continue typing or start a new call.");
 });
 window.addEventListener("ic:network-interrupt",()=>{if(state==="active")pause("Connection interrupted. Saved answers remain. Resume after syncing.");else window.icSetCallPaused(true);});
 window.addEventListener("ic:camera-lost",()=>pause("Camera disconnected. Reconnect your camera and resume."));
 window.addEventListener("ic:room-state",()=>{if(terminal())complete();});
 window.addEventListener("ic:voice-suspend",()=>{if(state==="active")pause(timed?"Voice paused while the page was inactive. Your timer continues; resume promptly.":"Call paused while the page was inactive. Resume when ready.");});
 leave.addEventListener("click",event=>{
  if(main.dataset.saving==="true"){event.preventDefault();notice.textContent="Answer submission is in progress. Check its outcome before leaving.";return;}
 });
 function warn(event){if(answer.value.trim()||main.dataset.saving==="true"){event.preventDefault();event.returnValue="";}}
 let watching=false;
 function updateWarning(){
  const needed=!!answer.value.trim()||main.dataset.saving==="true";
  if(needed&&!watching){window.addEventListener("beforeunload",warn);watching=true;}
  if(!needed&&watching){window.removeEventListener("beforeunload",warn);watching=false;}
 }
 answer.addEventListener("input",updateWarning);
 window.addEventListener("ic:answer-saved",updateWarning);
 window.addEventListener("ic:room-state",updateWarning);
 time();render(main.dataset.waiting==="true"?"Preparing your interview...":timed?"Start call when you are ready.":"Start call to read questions aloud and send spoken answers after 3 seconds of silence.");
 if(terminal())complete();
})();
