/* Optional local call presentation; persisted interview lifecycle is independent. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),start=document.querySelector("#call-start");
 const end=document.querySelector("#call-end"),timer=document.querySelector("#timer");
 const notice=document.querySelector("#call-status"),answer=document.querySelector("#answer");
 const main=document.querySelector("#main"),leave=document.querySelector("#leave-studio");
 let state="ready",elapsed=0,since=null,tick=null;
 const terminal=()=>["submitted","evaluating","completed","evaluation_failed"].includes(main.dataset.sessionStatus);
 function time(){
  const seconds=Math.floor((elapsed+(since===null?0:performance.now()-since))/1000);
  timer.textContent=[Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,"0")).join(":");
 }
 function freeze(){if(since!==null){elapsed+=performance.now()-since;since=null;}clearInterval(tick);tick=null;time();}
 function render(message){
  stage.dataset.callState=state;
  start.textContent=state==="active"?"Pause call":state==="paused"?"Resume call":"Start call";
  start.disabled=terminal()||state==="completed";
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
 start.addEventListener("click",()=>{
  if(terminal()||document.hidden)return;
  if(state==="active"){pause("Call paused. You can still type or review your answer.");return;}
  if(state==="ready"||state==="ended")elapsed=0;
  since=performance.now();state="active";window.icSetCallPaused(false);
  time();tick=setInterval(time,1000);
  render("Local practice call active. Use Read question or Dictate answer when ready.");
 });
 end.addEventListener("click",()=>{
  if(!["active","paused"].includes(state))return;
  freeze();state="ended";window.icSetCallPaused(true);
  render("Voice call ended. Saved interview remains available; continue typing or start a new call.");
 });
 window.addEventListener("ic:room-state",()=>{if(terminal())complete();});
 window.addEventListener("ic:voice-suspend",()=>{if(state==="active")pause("Call paused while the page was inactive. Resume when ready.");});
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
 time();render("Start a local practice call, or continue with text practice. No live connection.");
 if(terminal())complete();
})();
