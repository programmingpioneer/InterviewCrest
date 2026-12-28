(() => {
 "use strict";
 const toggle=document.querySelector("#dictate-answer"),notice=document.querySelector("#dictation-status");
 const answer=document.querySelector("#answer"),submit=document.querySelector("#answer-form button[type=submit]");
 const stage=document.querySelector(".call-stage"),turns=window.icVoiceTurns;
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
 const limits={check:8000,start:8000,listen:60000,stop:3000};
 const mute=document.querySelector("#mute"),send=document.querySelector("#send-turn");
 const main=document.querySelector("#main");
 const timed=main?.dataset.timed==="true";
 const topicVoice=!!(main?.dataset.topic||main?.dataset.guest);
 const guestVoice=!!main?.dataset.guest;
 const pauseWindow=text=>/\b(?:and|or|but|because|so|if|when|while|with|by|to|for|then|that|the|a|an|of|from|such as|for example|first of all)[,\s]*$/i.test(text.trim())?5000:3000;
 const form=document.querySelector("#answer-form");
 const viewText=value=>{if(topicVoice)window.dispatchEvent(new CustomEvent("ic:live-caption",{detail:value}));};
 const canSendDraft=()=>topicVoice&&!session&&stage.dataset.callState==="active"&&!document.hidden&&!answer.disabled&&!answer.readOnly&&!submit.disabled&&main.dataset.saving!=="true"&&!!answer.value.trim();
 let session=null;
 function finishTimedTurn(){
  if(!timed||document.hidden||window.ICCloudVoice?.usingHosted())return;
  if(answer.value.trim()&&!answer.disabled&&!answer.readOnly)form.requestSubmit();
  else window.dispatchEvent(new Event("ic:skip-turn"));
 }
 if(timed)window.addEventListener("ic:turn-timeout",()=>{
  if(session&&current(session)){
   session.deadline=true;session.auto=true;
   if(["checking","starting"].includes(session.phase)){finish(session,"Answer timer ended.",{abort:true});finishTimedTurn();}
   else stop(session);
  }else finishTimedTurn();
 });
 function syncSend(){
  if(window.ICCloudVoice?.usingHosted())return;
  if(send)send.disabled=!(canSendDraft()||(session&&session.phase==="listening"&&session.finalText.trim()&&!session.truncated&&!session.partial));
 }
 mute?.addEventListener("click",()=>{
  const muted=stage.dataset.muted!=="true";
  stage.dataset.muted=String(muted);
  mute.textContent=muted?"Unmute":"Mute";
  mute.setAttribute("aria-pressed",String(muted));
  if(muted&&session)finish(session,topicVoice?"Muted. Submit the captured answer or unmute to continue.":"Muted. You can edit the transcript.",{abort:true});
  syncControl();
  if(!muted&&stage.dataset.callState==="active"&&turns.state()==="idle"&&!toggle.disabled)toggle.click();
 });
 send?.addEventListener("click",()=>{
  if(send.disabled)return;
  if(canSendDraft()){form.requestSubmit();syncSend();return;}
  if(!session||!current(session))return;
  session.auto=true;
  stop(session);
 });
 const supported=turns&&Recognition&&"processLocally" in Recognition.prototype&&typeof Recognition.available==="function";
 if(!supported){if(mute)mute.disabled=true;toggle.disabled=true;notice.textContent=topicVoice?"On-device captions aren't supported in this browser. Use a browser with on-device English speech recognition.":"On-device voice input is unavailable in this browser. Type your answer instead.";return;}
 if(topicVoice){
  window.addEventListener("ic:room-state",syncSend);
  answer.addEventListener("input",syncSend);
 }
 function current(s){return session===s&&turns.owns(s.lease);}
 function clear(s){clearTimeout(s.timer);s.timer=0;}
 function clearQuiet(s){clearTimeout(s.quiet);delete stage.dataset.quietUntil;delete stage.dataset.quietWindowMs;}
 function clearNudge(s){clearTimeout(s.nudge);s.nudge=0;}
 function arm(s,ms,fn){clear(s);s.timer=setTimeout(()=>{if(current(s))fn();},ms);}
 function finish(s,message,{abort=false,metrics=false}={}){
  if(session!==s)return;
  clear(s);clearQuiet(s);clearNudge(s);session=null;syncSend();
  const recognition=s.recognition;
  if(recognition){
   recognition.onstart=recognition.onresult=recognition.onerror=recognition.onend=recognition.onspeechstart=recognition.onspeechend=null;
   if(abort){try{recognition.abort();}catch{}}
  }
  stage.dataset.listening="false";if(guestVoice)stage.dataset.candidateSpeaking="false";
  stage.dataset.dictationState="idle";
  toggle.textContent="Dictate answer";toggle.setAttribute("aria-pressed","false");
  answer.readOnly=s.previous.readOnly;submit.disabled=s.previous.submit||answer.disabled;
  turns.release(s.lease);
  notice.textContent=message;
  viewText(answer.value.trim());syncSend();
  if(metrics&&!s.truncated&&s.startedAt!==null&&s.finalText.trim()){
   window.dispatchEvent(new CustomEvent("ic:dictation-complete",{detail:{text:s.finalText,elapsedMs:(s.stoppedAt??performance.now())-s.startedAt}}));
  }
 }
 // Repeat may interrupt an idle microphone, never an in-flight answer or spoken draft.
 window.icReleaseListeningForRepeat=()=>{
  if(!session)return true;
  if(session.phase==="stopping"||session.speaking||session.partial||answer.value.trim())return false;
  finish(session,"Microphone paused for question playback.",{abort:true});
  syncControl();
  return true;
 };
 function stop(s){
  if(!current(s)||s.phase==="stopping")return;
  if(s.phase==="checking"||s.phase==="starting"){
   finish(s,guestVoice?"Voice input cancelled. Retry microphone.":"Voice input cancelled. You can type or try again.",{abort:true});return;
  }
  clearQuiet(s);clearNudge(s);s.stoppedAt=performance.now();s.phase="stopping";syncSend();stage.dataset.dictationState="stopping";toggle.textContent="Finishing dictation...";
  notice.textContent=topicVoice?"Finishing transcription…":"Finishing transcription. Review your answer next.";
  arm(s,limits.stop,()=>{finish(s,"Dictation stopped. Review captured text.",{abort:true,metrics:true});if(s.deadline)finishTimedTurn();});
  try{s.recognition.stop();}catch{finish(s,"Dictation interrupted. Review captured text.",{abort:true,metrics:true});if(s.deadline)finishTimedTurn();}
 }
 function syncControl(){
  if(window.ICCloudVoice?.usingHosted())return;
  toggle.disabled=stage.dataset.muted==="true"||!session&&(answer.disabled||answer.readOnly||submit.disabled);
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
  arm(s,limits.check,()=>finish(s,"Local speech check timed out. Retry the microphone.",{abort:true}));
  try{
   const available=await Recognition.available({langs:["en-US"],processLocally:true});
   if(!current(s))return;
   if(available!=="available"){finish(s,topicVoice?"English speech recognition unavailable. Retry microphone to prepare speech support.":"Local English speech pack unavailable. Use text input instead.");return;}
   const recognition=new Recognition();s.recognition=recognition;
   recognition.lang="en-US";recognition.processLocally=true;
   if(recognition.processLocally!==true)throw Error("Local speech unavailable");
   recognition.continuous=true;recognition.interimResults=stage.dataset.callState==="active";
   function activity(){
    clearQuiet(s);
    if(!current(s)||s.phase!=="listening"||stage.dataset.callState!=="active")return;
    if(s.speaking||s.partial){if(guestVoice)notice.textContent="Listening to your answer...";return;}
    if(!s.finalText.trim()||s.truncated)return;
    const delay=guestVoice?pauseWindow(s.finalText):3000;
    notice.textContent=guestVoice?(delay>3000?"Take your time. Continue speaking or submit when ready.":"Finishing your answer after a brief pause."):(topicVoice?"Sending after 3 seconds of silence. Or choose Submit & next.":"Sending after 3 seconds of silence. Mute to review instead.");
    stage.dataset.quietWindowMs=String(delay);
    stage.dataset.quietUntil=String(performance.now()+delay);
    s.quiet=setTimeout(()=>{
     if(current(s)&&!document.hidden&&s.phase==="listening"&&stage.dataset.callState==="active"&&!s.speaking&&!s.partial&&s.finalText.trim()){
      s.auto=true;stop(s);
     }
    },delay);
   }
   recognition.onspeechstart=()=>{if(!current(s)||s.phase!=="listening")return;clearNudge(s);s.speaking=true;if(guestVoice)stage.dataset.candidateSpeaking="true";if(timed)window.dispatchEvent(new Event("ic:speech-start"));activity();};
   recognition.onspeechend=()=>{if(!current(s)||s.phase!=="listening")return;s.speaking=false;if(guestVoice)stage.dataset.candidateSpeaking="false";activity();};
   s.phase="starting";stage.dataset.dictationState="starting";
   notice.textContent="Starting local microphone recognition...";
   recognition.onstart=()=>{
    if(!current(s)||s.phase!=="starting")return;
    s.phase="listening";if(guestVoice)stage.dataset.candidateSpeaking="false";s.startedAt=performance.now();stage.dataset.listening="true";stage.dataset.dictationState="listening";
    toggle.textContent="Stop dictation";toggle.setAttribute("aria-pressed","true");
    notice.textContent=stage.dataset.callState==="active"?(guestVoice?"Your turn. Speak when ready.":"Listening. Pause for 3 seconds to send."):"Listening locally. Stop to review your answer.";
    if(guestVoice)s.nudge=setTimeout(()=>{if(current(s)&&!document.hidden&&s.phase==="listening"&&stage.dataset.callState==="active"&&!s.speaking&&!s.partial&&!s.finalText.trim())notice.textContent="Take your time. Speak when you are ready.";},9000);
    arm(s,timed?120000:limits.listen,()=>{if(timed)s.auto=true;stop(s);});
   };
   recognition.onresult=event=>{
    if(!current(s)||!["listening","stopping"].includes(s.phase))return;
    s.partial=Array.from(event.results).some(result=>!result.isFinal);if(Array.from(event.results).some(result=>result[0]?.transcript?.trim()))clearNudge(s);
    if(timed&&Array.from(event.results).some(result=>result[0]?.transcript?.trim()))window.dispatchEvent(new Event("ic:speech-start"));
    if(s.phase==="stopping"&&s.auto&&s.partial&&!s.deadline)s.auto=false;
    const final=Array.from(event.results).filter(result=>result.isFinal).map(result=>result[0].transcript.trim()).join(" ");
    const full=[s.original,final].filter(Boolean).join(" ");
    const interim=Array.from(event.results).filter(result=>!result.isFinal).map(result=>result[0].transcript.trim()).join(" ");
    viewText([full,interim].filter(Boolean).join(" ").slice(0,4000));
    s.finalText=final;s.truncated=full.length>4000;syncSend();
    answer.value=full.slice(0,4000);answer.dispatchEvent(new Event("input"));
    if(timed&&answer.value.trim())window.dispatchEvent(new CustomEvent("ic:voice-captured",{detail:{text:answer.value.trim(),elapsedMs:Math.max(0,performance.now()-(s.startedAt??performance.now()))}}));
    if(answer.value.length>=4000)stop(s);else activity();
   };
   recognition.onerror=event=>{
    const denied = event?.error === "not-allowed" || event?.error === "service-not-allowed";
    if(current(s)){finish(s,topicVoice?(denied?"Microphone access denied. In your browser site settings, allow microphone access, then retry.":"Voice input interrupted. You can submit the captured answer or retry the microphone."):(denied?"Microphone access denied. Check permissions or type your answer.":"Voice input interrupted. Review captured text or type your answer."),{abort:true});if(s.deadline)finishTimedTurn();}
   };
   recognition.onend=()=>{
    if(!current(s))return;
    if(timed&&s.deadline){finish(s,"Answer timer ended.",{metrics:true});finishTimedTurn();return;}
    if(s.auto&&!s.truncated&&s.finalText.trim()&&!document.hidden&&stage.dataset.callState==="active"){
     finish(s,"Sending your answer...",{metrics:true});
     document.querySelector("#answer-form").requestSubmit();
     return;
    }
    finish(s,topicVoice?(s.finalText.trim()?"Use Submit & next to send the captured answer, or retry the microphone.":"No speech captured. Retry the microphone."):(s.truncated?"Answer limit reached. Review and edit the captured text.":s.finalText.trim()?"Review and edit the transcript before submitting.":"No speech captured. Try again or type your answer."),{metrics:true});
   };
   arm(s,limits.start,()=>finish(s,"Microphone did not start. Check your browser permission prompt and retry the microphone.",{abort:true}));
   recognition.start();
  }catch{if(current(s))finish(s,topicVoice?"Local voice input unavailable. Check your microphone, then retry.":"Local voice input unavailable. Type your answer instead.",{abort:true});}
  finally{syncControl();}
 });
 new MutationObserver(()=>{
  if(answer.disabled&&session)finish(session,"Voice input stopped because the question changed.",{abort:true});
  syncControl();syncSend();
 }).observe(answer,{attributes:true,attributeFilter:["disabled","readonly"]});
 new MutationObserver(syncControl).observe(submit,{attributes:true,attributeFilter:["disabled"]});
 window.addEventListener("ic:voice-suspend",()=>{if(session)finish(session,"Voice input stopped. Review any captured text.",{abort:true});syncControl();});
 window.addEventListener("ic:answer-saved",()=>{if(session)finish(session,"Voice input stopped.",{abort:true});syncControl();});
 syncControl();
})();
