(() => {
 "use strict";
 const toggle=document.querySelector("#dictate-answer"),notice=document.querySelector("#dictation-status");
 const answer=document.querySelector("#answer"),submit=document.querySelector("#answer-form button[type=submit]");
 const stage=document.querySelector(".call-stage"),turns=window.icVoiceTurns;
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
 const limits={check:8000,start:8000,listen:60000,stop:3000};
 let session=null;
 const supported=turns&&Recognition&&"processLocally" in Recognition.prototype&&typeof Recognition.available==="function";
 if(!supported){toggle.disabled=true;notice.textContent="On-device voice input is unavailable in this browser. Type your answer instead.";return;}
 function current(s){return session===s&&turns.owns(s.lease);}
 function clear(s){clearTimeout(s.timer);s.timer=0;}
 function arm(s,ms,fn){clear(s);s.timer=setTimeout(()=>{if(current(s))fn();},ms);}
 function finish(s,message,{abort=false,metrics=false}={}){
  if(session!==s)return;
  clear(s);session=null;
  const recognition=s.recognition;
  if(recognition){
   recognition.onstart=recognition.onresult=recognition.onerror=recognition.onend=null;
   if(abort){try{recognition.abort();}catch{}}
  }
  stage.dataset.listening="false";
  stage.dataset.dictationState="idle";
  toggle.textContent="Dictate answer";toggle.setAttribute("aria-pressed","false");
  answer.readOnly=s.previous.readOnly;submit.disabled=s.previous.submit||answer.disabled;
  turns.release(s.lease);
  notice.textContent=message;
  if(metrics&&!s.truncated&&s.startedAt!==null&&s.finalText.trim()){
   window.dispatchEvent(new CustomEvent("ic:dictation-complete",{detail:{text:s.finalText,elapsedMs:(s.stoppedAt??performance.now())-s.startedAt}}));
  }
 }
 function stop(s){
  if(!current(s)||s.phase==="stopping")return;
  if(s.phase==="checking"||s.phase==="starting"){
   finish(s,"Voice input cancelled. You can type or try again.",{abort:true});return;
  }
  s.stoppedAt=performance.now();s.phase="stopping";stage.dataset.dictationState="stopping";toggle.textContent="Finishing dictation...";
  notice.textContent="Finishing transcription. Review your answer next.";
  arm(s,limits.stop,()=>finish(s,"Dictation stopped. Review captured text or type your answer.",{abort:true}));
  try{s.recognition.stop();}catch{finish(s,"Dictation interrupted. Review captured text.",{abort:true});}
 }
 function syncControl(){
  toggle.disabled=!session&&(answer.disabled||answer.readOnly||submit.disabled);
 }
 toggle.addEventListener("click",async()=>{
  if(session){stop(session);return;}
  if(document.hidden||answer.disabled||answer.readOnly||submit.disabled)return;
  const lease=turns.acquire("dictation");
  if(!lease){notice.textContent="Stop the current audio operation first.";return;}
  const s={lease,phase:"checking",recognition:null,timer:0,startedAt:null,finalText:"",truncated:false,
           original:answer.value.trim(),previous:{readOnly:answer.readOnly,submit:submit.disabled}};
  session=s;answer.readOnly=true;submit.disabled=true;
  stage.dataset.dictationState="checking";toggle.textContent="Cancel voice setup";
  notice.textContent="Checking local English speech support...";
  arm(s,limits.check,()=>finish(s,"Local speech check timed out. Type your answer or try again.",{abort:true}));
  try{
   const available=await Recognition.available({langs:["en-US"],processLocally:true});
   if(!current(s))return;
   if(available!=="available"){finish(s,"Local English speech pack unavailable. Use text input instead.");return;}
   const recognition=new Recognition();s.recognition=recognition;
   recognition.lang="en-US";recognition.processLocally=true;
   if(recognition.processLocally!==true)throw Error("Local speech unavailable");
   recognition.continuous=true;recognition.interimResults=false;
   s.phase="starting";stage.dataset.dictationState="starting";
   notice.textContent="Starting local microphone recognition...";
   recognition.onstart=()=>{
    if(!current(s)||s.phase!=="starting")return;
    s.phase="listening";s.startedAt=performance.now();stage.dataset.listening="true";stage.dataset.dictationState="listening";
    toggle.textContent="Stop dictation";toggle.setAttribute("aria-pressed","true");
    notice.textContent="Listening locally. Stop to review your answer.";
    arm(s,limits.listen,()=>stop(s));
   };
   recognition.onresult=event=>{
    if(!current(s)||!["listening","stopping"].includes(s.phase))return;
    const final=Array.from(event.results).filter(result=>result.isFinal).map(result=>result[0].transcript.trim()).join(" ");
    const full=[s.original,final].filter(Boolean).join(" ");
    s.finalText=final;s.truncated=full.length>4000;
    answer.value=full.slice(0,4000);answer.dispatchEvent(new Event("input"));
    if(answer.value.length>=4000)stop(s);
   };
   recognition.onerror=()=>{
    if(current(s))finish(s,"Voice input interrupted. Review captured text or type your answer.",{abort:true});
   };
   recognition.onend=()=>{
    if(!current(s))return;
    finish(s,s.truncated?"Answer limit reached. Review and edit the captured text.":s.finalText.trim()?"Review and edit the transcript before submitting.":"No speech captured. Try again or type your answer.",{metrics:true});
   };
   arm(s,limits.start,()=>finish(s,"Microphone did not start. Type your answer or try again.",{abort:true}));
   recognition.start();
  }catch{if(current(s))finish(s,"Local voice input unavailable. Type your answer instead.",{abort:true});}
  finally{syncControl();}
 });
 new MutationObserver(()=>{
  if(answer.disabled&&session)finish(session,"Voice input stopped because the question changed.",{abort:true});
  syncControl();
 }).observe(answer,{attributes:true,attributeFilter:["disabled","readonly"]});
 new MutationObserver(syncControl).observe(submit,{attributes:true,attributeFilter:["disabled"]});
 window.addEventListener("ic:voice-suspend",()=>{if(session)finish(session,"Voice input stopped. Review any captured text.",{abort:true});syncControl();});
 window.addEventListener("ic:answer-saved",()=>{if(session)finish(session,"Voice input stopped.",{abort:true});syncControl();});
 syncControl();
})();
