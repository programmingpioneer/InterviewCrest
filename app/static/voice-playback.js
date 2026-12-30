/* Explicit local-only interviewer speech playback. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),button=document.querySelector("#read-question");
 const choice=document.querySelector("#local-voice"),rate=document.querySelector("#voice-rate");
 const notice=document.querySelector("#playback-status"),answer=document.querySelector("#answer");
 const question=document.querySelector("#question-text"),turns=window.icVoiceTurns;
 const room=document.querySelector("#main");
 const guestRoom=!!room?.dataset.guest;const timed=room?.dataset.timed==="true";
 const fallback=()=>{if(timed)window.dispatchEvent(new Event("ic:playback-failed"))};
 const topicRoom=!!(room?.dataset.topic||guestRoom);
 const allowedRates=guestRoom?[0.85,1,1.15,1.25]:[0.8,1,1.15];
 function say(text){
  notice.textContent=text;
  const inline=topicRoom&&document.querySelector("#topic-action-note");
  if(inline){inline.hidden=false;inline.textContent=text;}
 }
 const synth=window.speechSynthesis,Utterance=window.SpeechSynthesisUtterance;
 if(!turns){button.disabled=choice.disabled=rate.disabled=true;notice.textContent="Local playback unavailable. Read the question on screen.";return;}
 let voices=[],active=null,topicPrefs=null,lastStartedPrompt=null;
 const voiceKey=v=>v?.voiceURI||v?.name||"";
 if(topicRoom){
  try{topicPrefs=JSON.parse((guestRoom&&sessionStorage.getItem("ic:guest-audio:"+room.dataset.guest))||sessionStorage.getItem(guestRoom?"ic:guest-audio":"ic:topic-audio")||"null");}catch{}
  if(allowedRates.includes(Number(topicPrefs?.rate)))rate.value=String(Number(topicPrefs.rate));
 }
 function refreshVoices(){
  const selected=topicPrefs?.voice||voiceKey(voices[Number(choice.value)]);
  if(guestRoom&&window.ICCloudVoice?.isVoice(selected)){
   const meta=window.ICCloudVoice.voiceInfo(selected),name=meta?.label||topicPrefs?.voiceName||selected.replace("cloud:","");
   const avatar=meta?.avatar_id||window.ICAvatar?.avatarFor(selected)||"neutral";
   voices=[{voiceURI:selected,name,cloud:true,avatar,lang:"en-US"}];
   choice.replaceChildren(new Option(name,"0"));choice.value="0";choice.disabled=!!active;
   window.ICAvatar?.setIdentity(avatar,name);return;
  }
  if(guestRoom&&window.ICStudioVoice?.isStudio(selected)){
   const avatar=selected==="studio:maya"?"maya":"alex",name=window.ICAvatar?.voiceName(selected)|| (avatar==="maya"?"Zira":"David");
   voices=[{voiceURI:selected,name,studio:true,avatar,lang:"en-US"}];
   choice.replaceChildren(new Option(name,"0"));choice.value="0";choice.disabled=!!active;
   window.ICAvatar?.setIdentity(avatar,name);return;
  }
  try{voices=synth.getVoices().filter(v=>v.localService===true&&/^en(?:[-_]|$)/i.test(v.lang));}
  catch{voices=[];}
  choice.replaceChildren();
  if(!voices.length){choice.add(new Option("No local English voice",""));choice.disabled=true;return;}
  voices.forEach((v,i)=>choice.add(new Option(v.name+" ("+v.lang+")",String(i))));
  const previous=voices.findIndex(v=>voiceKey(v)===selected);
  const preferred=voices.findIndex(v=>v.default);
  if(guestRoom&&selected&&previous<0){choice.add(new Option("Selected voice unavailable",""));choice.value="";choice.disabled=true;return;}
  choice.value=String(previous>=0?previous:preferred>=0?preferred:0);
  choice.disabled=!!active;
  if(guestRoom){const selectedVoice=voices[Number(choice.value)];const known=window.ICAvatar?.avatarFor(selectedVoice?.name);window.ICAvatar?.setIdentity(known||"neutral",window.ICAvatar?.voiceName(voiceKey(selectedVoice),selectedVoice?.name));}
 }
 function finish(s,message,cancel=false){
  if(active!==s)return;
  active=null;clearTimeout(s.timer);
  if(s.utterance){s.utterance.onstart=s.utterance.onend=s.utterance.onerror=s.utterance.onboundary=null;}
  s.abort?.abort();s.player?.stop();window.ICAvatar?.stop();
  if(cancel){try{synth?.cancel();}catch{}}
  stage.dataset.speaking="false";stage.dataset.playbackState="idle";
  button.textContent="Repeat";button.setAttribute("aria-pressed","false");
  choice.disabled=!voices.length;rate.disabled=false;turns.release(s.lease);
  notice.textContent=message;s.done?.();
 }
 function stop(message){if(active)finish(active,message,true);}
 function arm(s,ms,message){
  clearTimeout(s.timer);s.timer=setTimeout(()=>{if(active===s&&turns.owns(s.lease)){finish(s,message,true);fallback();}},ms);
 }
 function startStudio(s,voice,lead,closing=false){
  s.abort=new AbortController();
  const payload={voice:voice.voiceURI,rate:String(rate.value||"1"),index:Number(document.querySelector("#guest-progress")?.value||0),lead:!!lead,closing};
  arm(s,10000,"Studio voice did not start. Retry when ready.");
  window.ICStudioVoice.request("/api/v1/guest-interviews/"+room.dataset.guest+"/voice",payload,s.abort.signal).then(data=>{
   if(active!==s||!turns.owns(s.lease)||s.abort.signal.aborted)return;
   s.player=window.ICStudioVoice.playback(data,{
    start:()=>{if(active!==s||!turns.owns(s.lease))return;s.started=true;if(!closing)lastStartedPrompt=s.key;stage.dataset.speaking="true";stage.dataset.playbackState="speaking";notice.textContent=closing?"Interview closing.":"Interviewer is speaking.";arm(s,Math.min(90000,data.duration+4000),"Voice playback timed out.");},
    end:()=>{if(active!==s||!turns.owns(s.lease))return;finish(s,closing?"Interview complete.":"Playback finished. Your turn to answer.");if(!closing)window.dispatchEvent(new Event("ic:spoken"));},
    error:()=>{if(active===s){finish(s,"Studio voice unavailable. Retry when ready.",true);if(!closing)fallback();}}
   });
   s.player.begin();
  }).catch(()=>{if(active===s){finish(s,"Studio voice temporarily unavailable. Retry.",true);if(!closing)fallback();}});
 }
 function startHosted(s,voice,closing=false){
  const index=Number(document.querySelector("#guest-progress")?.value||0);
  const kind=closing?"closing":lastStartedPrompt===s.key?"repeat":index===0?"opening":"question";
  arm(s,18000,"Hosted voice did not start. Retry or use a browser voice.");
  s.player=window.ICCloudVoice.speak(voice.voiceURI,index,kind,rate.value,{
   start:()=>{if(active!==s||!turns.owns(s.lease))return;s.started=true;
     if(!closing){lastStartedPrompt=s.key;if(kind!=="repeat")window.ICCloudVoice?.prefetchNext?.(index,voice.voiceURI);}stage.dataset.speaking="true";stage.dataset.playbackState="speaking";notice.textContent="Interviewer is speaking.";arm(s,90000,"Hosted playback timed out.");},
   end:()=>{if(active!==s)return;finish(s,closing?"Interview complete.":"Playback finished. Your turn to answer.");if(!closing)window.dispatchEvent(new Event("ic:spoken"));},
   error:()=>{if(active===s){finish(s,"Hosted interviewer voice unavailable.",true);window.ICCloudVoice.ttsFailure();}}
  });s.player.begin();
 }
 window.icChooseBrowserVoice=()=>{
  let available=[];try{available=synth.getVoices().filter(v=>v.localService===true&&/^en(?:[-_]|$)/i.test(v.lang));}catch{}
  if(!available.length)return false;
  const identity=window.ICAvatar?.avatarFor(topicPrefs?.voice);
  const selected=available.find(v=>window.ICAvatar?.avatarFor(v.name)===identity)||available.find(v=>v.default)||available[0];
  topicPrefs={...topicPrefs,voice:voiceKey(selected),voiceName:selected.name};
  refreshVoices();return true;
 };
 button.addEventListener("click",()=>{
  if(active){stop("Playback stopped. Read the question or play it again.");return;}
  if(topicRoom&&turns.state()==="dictation"&&window.icReleaseListeningForRepeat?.()===false){
   say("Finish or submit your current answer before repeating the question.");return;
  }
  if(document.hidden||answer.disabled||answer.readOnly){say("No active question available for playback.");return;}
  refreshVoices();
  const voice=choice.value!==""?voices[Number(choice.value)]:null;
  if(!voice){say(guestRoom&&topicPrefs?.voice?"Selected voice unavailable. Restore the voice or return to Configure.":"No local English voice available. Read the question on screen.");fallback();return;}
  const questionText=question.textContent.trim();
  const key=String(document.querySelector("#guest-progress")?.value??"")+":"+questionText;
  let lead=guestRoom&&lastStartedPrompt!==key?String(room.dataset.leadIn||"").trim():"";
  if(guestRoom){const name=window.ICAvatar?.voiceName(voiceKey(voice),voice.name)||"your interviewer";lead=lead.replace("I'm Alex,",()=> "I'm "+name+",");}
  const text=lead&&lead.length<=120?lead+" "+questionText:questionText;
  if(!questionText||text.length>500){notice.textContent="Question cannot be played. Read it on screen.";return;}
  const lease=turns.acquire("playback");
  if(!lease){say("Pause the call or stop the current audio operation before trying again.");return;}
  if(voice.cloud){
   const s={lease,timer:0,started:false,questionText,key};active=s;choice.disabled=rate.disabled=true;
   stage.dataset.playbackState="starting";notice.textContent="Preparing hosted interviewer voice...";
   startHosted(s,voice);return;
  }
  if(voice.studio){
   const s={lease,timer:0,started:false,questionText,key};
   active=s;choice.disabled=rate.disabled=true;stage.dataset.playbackState="starting";button.textContent="Stop playback";button.setAttribute("aria-pressed","true");notice.textContent="Preparing interviewer voice...";
   startStudio(s,voice,!!lead);return;
  }
  let utterance;
  try{
   utterance=new Utterance(text);utterance.voice=voice;utterance.lang=voice.lang;
   const speed=Number(rate.value);utterance.rate=allowedRates.includes(speed)?speed:1;utterance.volume=.9;
  }catch{turns.release(lease);notice.textContent="Local playback unavailable.";return;}
  const s={lease,utterance,timer:0,started:false,questionText,key};
  active=s;choice.disabled=rate.disabled=true;
  stage.dataset.playbackState="starting";button.textContent="Stop playback";button.setAttribute("aria-pressed","true");
  notice.textContent="Starting local interviewer voice...";
  const inline=topicRoom&&document.querySelector("#topic-action-note");
  if(inline){inline.hidden=true;inline.textContent="";}
  utterance.onstart=()=>{
   if(active!==s||!turns.owns(lease)||s.started)return;
   s.started=true;if(guestRoom)lastStartedPrompt=s.key;stage.dataset.speaking="true";stage.dataset.playbackState="speaking";
   notice.textContent="Interviewer is speaking.";window.ICAvatar?.browserStart();
   arm(s,90000,"Playback timed out. Read the question on screen.");
  };
  utterance.onend=()=>{if(active===s&&turns.owns(lease)){finish(s,"Playback finished. Your turn to answer.");window.dispatchEvent(new Event("ic:spoken"));}};
  utterance.onerror=()=>{if(active===s&&turns.owns(lease)){finish(s,"Playback interrupted. Read the question on screen.",true);fallback();}};
  arm(s,8000,"Playback did not start. Read the question or try again.");
  try{synth.speak(utterance);}catch{finish(s,"Local playback unavailable.",true);fallback();}
 });
 // The final answer is already persisted, and input devices are stopped before this local-only goodbye.
 if(guestRoom){
  window.icPlayClosing=()=>new Promise(resolve=>{
   if(document.hidden||room.dataset.closing!=="true"||room.dataset.sessionStatus!=="submitted"||active){resolve();return;}
   refreshVoices();const voice=choice.value!==""?voices[Number(choice.value)]:null;if(!voice){resolve();return;}
   turns.resume();const lease=turns.acquire("playback");if(!lease){resolve();return;}
   if(voice.cloud){const s={lease,timer:0,started:false,questionText:question.textContent.trim(),closing:true,done:resolve};active=s;stage.dataset.playbackState="starting";startHosted(s,voice,true);return;}
   if(voice.studio){const s={lease,timer:0,started:false,questionText:question.textContent.trim(),closing:true,done:resolve};active=s;stage.dataset.playbackState="starting";startStudio(s,voice,false,true);return;}
   let utterance;try{utterance=new Utterance("Thanks for your time. Let's review your interview.");utterance.voice=voice;utterance.lang=voice.lang;const speed=Number(rate.value);utterance.rate=allowedRates.includes(speed)?speed:1;utterance.volume=.9;}catch{turns.release(lease);resolve();return;}
   const s={lease,utterance,timer:0,started:false,questionText:question.textContent.trim(),closing:true,done:resolve};active=s;stage.dataset.playbackState="starting";
   utterance.onstart=()=>{if(active!==s||!turns.owns(lease))return;stage.dataset.speaking="true";stage.dataset.playbackState="speaking";window.ICAvatar?.browserStart();};
   utterance.onboundary=e=>{if(active===s)window.ICAvatar?.boundary(utterance.text,e.charIndex);};
   utterance.onend=()=>finish(s,"Interview complete.");utterance.onerror=()=>finish(s,"Interview complete.",true);
   s.timer=setTimeout(()=>finish(s,"Interview complete.",true),6500);
   try{synth.speak(utterance);}catch{finish(s,"Interview complete.",true);}
  });
  window.icStopClosing=()=>{if(active?.closing)finish(active,"Interview complete.",true);};
 }
 if(guestRoom){window.icSelectedVoiceReady=()=>{refreshVoices();return choice.value!==""&&!!voices[Number(choice.value)];};choice.addEventListener("change",()=>{topicPrefs={voice:voiceKey(voices[Number(choice.value)]),rate:rate.value};});rate.addEventListener("change",()=>{topicPrefs={voice:voiceKey(voices[Number(choice.value)]),rate:rate.value};});}
 synth?.addEventListener?.("voiceschanged",refreshVoices);
 window.addEventListener("ic:voice-suspend",()=>stop("Playback stopped while the studio was inactive."));
 window.addEventListener("ic:answer-saved",()=>stop("Playback stopped."));
 document.querySelector("#answer-form").addEventListener("submit",()=>stop("Playback stopped for answer submission."),true);
 new MutationObserver(()=>{if(active&&question.textContent.trim()!==active.questionText)stop("Question changed. Playback stopped.");}).observe(question,{childList:true,characterData:true,subtree:true});
 refreshVoices();
})();
