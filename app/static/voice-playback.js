/* Explicit local-only interviewer speech playback. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),button=document.querySelector("#read-question");
 const choice=document.querySelector("#local-voice"),rate=document.querySelector("#voice-rate");
 const notice=document.querySelector("#playback-status"),answer=document.querySelector("#answer");
 const question=document.querySelector("#question-text"),turns=window.icVoiceTurns;
 const synth=window.speechSynthesis,Utterance=window.SpeechSynthesisUtterance;
 if(!turns||!synth||!Utterance){button.disabled=choice.disabled=rate.disabled=true;notice.textContent="Local playback unavailable. Read the question on screen.";return;}
 let voices=[],active=null;
 function refreshVoices(){
  const selected=voices[Number(choice.value)]?.voiceURI;
  try{voices=synth.getVoices().filter(v=>v.localService===true&&/^en(?:[-_]|$)/i.test(v.lang));}
  catch{voices=[];}
  choice.replaceChildren();
  if(!voices.length){choice.add(new Option("No local English voice",""));choice.disabled=true;return;}
  voices.forEach((v,i)=>choice.add(new Option(v.name+" ("+v.lang+")",String(i))));
  const previous=voices.findIndex(v=>v.voiceURI===selected);
  const preferred=voices.findIndex(v=>v.default);
  choice.value=String(previous>=0?previous:preferred>=0?preferred:0);
  choice.disabled=!!active;
 }
 function finish(s,message,cancel=false){
  if(active!==s)return;
  active=null;clearTimeout(s.timer);
  s.utterance.onstart=s.utterance.onend=s.utterance.onerror=null;
  if(cancel){try{synth.cancel();}catch{}}
  stage.dataset.speaking="false";stage.dataset.playbackState="idle";
  button.textContent="Read question";button.setAttribute("aria-pressed","false");
  choice.disabled=!voices.length;rate.disabled=false;turns.release(s.lease);
  notice.textContent=message;
 }
 function stop(message){if(active)finish(active,message,true);}
 function arm(s,ms,message){
  clearTimeout(s.timer);s.timer=setTimeout(()=>{if(active===s&&turns.owns(s.lease))finish(s,message,true);},ms);
 }
 button.addEventListener("click",()=>{
  if(active){stop("Playback stopped. Read the question or play it again.");return;}
  if(document.hidden||answer.disabled||answer.readOnly){notice.textContent="No active question available for playback.";return;}
  refreshVoices();
  const voice=voices[Number(choice.value)];
  if(!voice){notice.textContent="No local English voice available. Read the question on screen.";return;}
  const text=question.textContent.trim();
  if(!text||text.length>500){notice.textContent="Question cannot be played. Read it on screen.";return;}
  const lease=turns.acquire("playback");
  if(!lease){notice.textContent="Stop the current audio operation first.";return;}
  let utterance;
  try{
   utterance=new Utterance(text);utterance.voice=voice;utterance.lang=voice.lang;
   const speed=Number(rate.value);utterance.rate=[0.8,1,1.15].includes(speed)?speed:1;
  }catch{turns.release(lease);notice.textContent="Local playback unavailable.";return;}
  const s={lease,utterance,timer:0,started:false};
  active=s;choice.disabled=rate.disabled=true;
  stage.dataset.playbackState="starting";button.textContent="Stop playback";button.setAttribute("aria-pressed","true");
  notice.textContent="Starting local interviewer voice...";
  utterance.onstart=()=>{
   if(active!==s||!turns.owns(lease)||s.started)return;
   s.started=true;stage.dataset.speaking="true";stage.dataset.playbackState="speaking";
   notice.textContent="Interviewer is speaking.";
   arm(s,90000,"Playback timed out. Read the question on screen.");
  };
  utterance.onend=()=>{if(active===s&&turns.owns(lease))finish(s,"Playback finished. Your turn to answer.");};
  utterance.onerror=()=>{if(active===s&&turns.owns(lease))finish(s,"Playback interrupted. Read the question or try again.",true);};
  arm(s,8000,"Playback did not start. Read the question or try again.");
  try{synth.speak(utterance);}catch{finish(s,"Local playback unavailable.",true);}
 });
 synth.addEventListener?.("voiceschanged",refreshVoices);
 window.addEventListener("ic:voice-suspend",()=>stop("Playback stopped while the studio was inactive."));
 window.addEventListener("ic:answer-saved",()=>stop("Playback stopped."));
 document.querySelector("#answer-form").addEventListener("submit",()=>stop("Playback stopped for answer submission."),true);
 new MutationObserver(()=>{if(active&&question.textContent.trim()!==active.utterance.text)stop("Question changed. Playback stopped.");}).observe(question,{childList:true,characterData:true,subtree:true});
 refreshVoices();
})();
