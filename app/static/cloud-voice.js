/* Explicitly consented, same-origin hosted speech. Default browser path stays intact. */
(()=>{
"use strict";
const $=id=>document.getElementById(id),room=document.querySelector("main[data-guest]"),setup=$("guest-setup");
if(!room&&!setup)return;
const endpoint=room?"/api/v1/guest-interviews/"+room.dataset.guest:"";
const Audio=window.AudioContext||window.webkitAudioContext;
let caps=null,capsPromise=null,context=null,consented=false,hosted=false,pending=null,session=null,draft=null,issueKind="";
const active=()=>room?.dataset.callState==="active"&&!document.hidden&&room.dataset.recovering!=="true";
const warmup=window.ICVoiceWarmup?.createWarmup((index,voice_id,signal)=>fetch(endpoint+"/voice/prefetch",{
 method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({index,voice_id}),signal,cache:"no-store",priority:"low"
}));
function cancelWarmup(){warmup?.cancel();}
function prefetchNext(current,id){
 if(!room||room.dataset.fastInterview!=="true"||!active()||!consented||!caps?.tts_ready||!isVoice(id))return;
 const index=Number(room.dataset.voicePrefetchIndex);
 if(!Number.isInteger(index)||index!==current+1)return;
 warmup?.warm(index,id.replace(/^cloud:/,""));
}
const accessError=reason=>["beta_access_required","sign_in_required"].includes(reason);
const accessMessage=reason=>reason==="sign_in_required"?"Sign in to use hosted voice, or use supported browser voice.":"Beta access required. Unlock access with the approved private code or use supported browser voice.";
function betaRequired(reason="beta_access_required"){
 const target=$("guest-message")||$("cloud-voice-message")||$("ic-speech-readiness");
 if(!target||$("beta-access-hint"))return;
 const note=document.createElement("p");note.id="beta-access-hint";note.setAttribute("role","status");
 note.textContent=reason==="sign_in_required"?"Sign in to use cloud AI and hosted voice. Reference practice and supported browser voice stay available. ":"Optional cloud AI requires a private beta code. Reference practice and supported browser voice stay available. ";
 const link=document.createElement("a");link.href=reason==="sign_in_required"?"/login":"/beta-access";link.textContent=reason==="sign_in_required"?"Sign in":"Unlock beta access";link.className="text-cobalt underline";if(room){link.target="_blank";link.rel="noopener";}
 note.append(link);target.insertAdjacentElement("afterend",note);
}
function capability(refresh=false){
 if(!capsPromise||refresh)capsPromise=fetch("/api/v1/voice/capabilities",{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null).then(x=>{caps=x||{enabled:false,stt_ready:false,tts_ready:false,voices:[]};if(accessError(caps.fallback_reason))betaRequired(caps.fallback_reason);return caps;});
 return capsPromise;
}
function supported(){return !!(navigator.mediaDevices?.getUserMedia&&window.MediaRecorder&&Audio);}
const setupReady=()=>!!(caps?.stt_ready&&supported());
const isVoice=id=>String(id||"").startsWith("cloud:");
const voiceInfo=id=>caps?.voices?.find(v=>"cloud:"+v.id===id)||null;
function unlock(){try{context=context&&context.state!=="closed"?context:new Audio();if(context.state==="suspended")context.resume().catch(()=>{});return context;}catch{return null;}}
async function json(path,data){
 const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),cache:"no-store"});
 const out=await r.json().catch(()=>null);
 if(accessError(out?.error)){betaRequired(out.error);throw Error(accessMessage(out.error));}
 if(!r.ok)throw Error(typeof out?.detail==="string"?out.detail:"Voice action unavailable. Retry.");
 return out;
}
function display(message,kind="",retry=false,browser=false){
 if(!room)return;issueKind=kind;
 const panel=$("cloud-voice-actions"),text=$("cloud-voice-message");
 if(panel){panel.hidden=!message&&!consented;text.textContent=message||"Hosted voice consent enabled.";$("cloud-retry").hidden=!retry;$("cloud-browser").hidden=!browser;if($("cloud-revoke-voice"))$("cloud-revoke-voice").hidden=!consented;}
 if(message)$("dictation-status").textContent=message;
}
function getPrefs(){try{return JSON.parse(sessionStorage.getItem("ic:guest-audio:"+room?.dataset.guest)||"{}")}catch{return {};}}
async function chooseConsent(){
 const dialog=$("cloud-voice-consent");
 if(!dialog)return false;
 return new Promise(resolve=>{
  const accept=$("cloud-consent-accept"),decline=$("cloud-consent-decline");
  const finish=value=>{accept.onclick=decline.onclick=null;dialog.removeEventListener("cancel",cancel);dialog.close();resolve(value);};
  const cancel=e=>{e.preventDefault();finish(false);};
  accept.onclick=()=>finish(true);decline.onclick=()=>finish(false);dialog.addEventListener("cancel",cancel,{once:true});
  if(!dialog.open)dialog.showModal();
 });
}
async function beginChoice(){
 await capability(true);
 const wantTts=isVoice(getPrefs().voice)&&caps?.tts_ready;
 if(!setupReady()&&!wantTts){if(isVoice(getPrefs().voice)){ttsFailure();return false;}return "browser";}
 if(!consented){
  const accepted=await chooseConsent();
  try{await json(endpoint+"/voice/consent",{granted:accepted,version:caps.consent_version});}
  catch(e){display(e.message,"stt",true,true);return false;}
  consented=accepted;hosted=accepted&&setupReady();
  if(!accepted){
   if(wantTts&&!window.icChooseBrowserVoice?.()){display("No available local interviewer voice. Select another voice or accept hosted voice.","tts",true);return false;}
   return "browser";
  }
 }
 hosted=consented&&setupReady();
 if(hosted){display(draft?"Recording is ready to retry.":pending?"Captured answer is ready to submit.":"Hosted speech ready. Your camera stays local.","stt",!!(draft||pending),true);refreshControls();return "hosted";}
 if(consented)display("Hosted interviewer voice enabled.","tts");
 return "browser";
}
function playWav(path,payload,callbacks={},rate=1){
 const controller=new AbortController(),ctx=unlock();let source=null,analyser=null,delayNode=null,tailTimer=0,frame=0,stopped=false,ended=false;
 window.ICAvatar?.prepareCloudAudio?.(ctx);
 function cleanup(){clearTimeout(tailTimer);if(frame)cancelAnimationFrame(frame);frame=0;window.ICAvatar?.stop();try{source?.disconnect();analyser?.disconnect();delayNode?.disconnect();}catch{}}
 function stop(){if(stopped)return;stopped=true;controller.abort();try{source?.stop();}catch{}cleanup();}
 async function begin(){
  try{
   if(!ctx)throw Error("Audio unavailable.");
   const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload),signal:controller.signal,cache:"no-store"});
   if(response.status===401){const out=await response.json().catch(()=>null);const reason=out?.error||caps?.fallback_reason;if(accessError(reason)){betaRequired(reason);throw Error(accessMessage(reason));}throw Error("Sign in to continue.");}
   if(!response.ok)throw Error("Hosted voice unavailable. Retry or choose browser voice.");
   const bytes=await response.arrayBuffer();if(stopped)return;
   const buffer=await ctx.decodeAudioData(bytes);if(stopped)return;
   if(ctx.state==="suspended")await ctx.resume();
   if(stopped)return;
   source=ctx.createBufferSource();source.buffer=buffer;source.playbackRate.value=Number(rate)||1;
   analyser=ctx.createAnalyser();analyser.fftSize=256;source.connect(analyser);
   // HeadAudio needs a short analysis lead; never delay voice availability for slow assets.
   const synced=await Promise.race([Promise.resolve(window.ICAvatar?.attachCloudAudio?.(ctx,source)).catch(()=>false),new Promise(resolve=>setTimeout(()=>resolve(false),220))]);
   if(stopped)return;
   if(synced&&typeof ctx.createDelay==="function"){delayNode=ctx.createDelay(.2);delayNode.delayTime.value=.08;analyser.connect(delayNode);delayNode.connect(ctx.destination)}else analyser.connect(ctx.destination);
   const samples=new Float32Array(analyser.fftSize);
   const meter=()=>{if(stopped||ended)return;analyser.getFloatTimeDomainData(samples);let total=0;for(const x of samples)total+=x*x;window.ICAvatar?.cloudAmplitude(Math.sqrt(total/samples.length));frame=requestAnimationFrame(meter);};
   source.onended=()=>{if(stopped||ended)return;ended=true;const finish=()=>{if(stopped)return;cleanup();callbacks.end?.()};if(delayNode)tailTimer=setTimeout(finish,90);else finish();};
   source.start();callbacks.start?.();meter();
  }catch(e){if(!stopped){cleanup();callbacks.error?.(e);}}
 }
 return {begin,stop};
}
const preview=(id,rate,callbacks)=>playWav("/api/v1/voice/preview",{voice_id:id.replace(/^cloud:/,"")},callbacks,rate);
function speak(id,index,kind,rate,callbacks){
 return playWav(endpoint+"/voice/speak",{index,kind,voice_id:id.replace(/^cloud:/,"")},callbacks,rate);
}
function ttsFailure(){display("Hosted interviewer voice unavailable. Retry or use a browser voice.","tts",true,true);}
function mediaMime(){
 for(const value of ["audio/webm;codecs=opus","audio/mp4","audio/webm"]){if(MediaRecorder.isTypeSupported?.(value))return value;}
 return "";
}
function refreshControls(){
 if(!room||!hosted)return;
 const mic=$("dictate-answer"),send=$("send-turn"),answer=$("answer");
 if(!mic||!send)return;
 mic.disabled=!active()||room.dataset.muted==="true"||room.dataset.saving==="true"||answer.disabled||room.dataset.speaking==="true"&&!session;
 if($("mute"))$("mute").disabled=false;
 send.disabled=!(session?.recording||pending||draft?.blob);
}
function release(s){
 if(!s)return;cancelAnimationFrame(s.frame);clearTimeout(s.stopTimer);
 try{s.stream?.getTracks().forEach(t=>t.stop());s.node?.disconnect();s.analyser?.disconnect();}catch{}
 if(s.lease)window.icVoiceTurns?.release(s.lease);
 if(session!==s)return;
 session=null;room.dataset.hostedRecording="false";room.dataset.quietUntil="0";
 room.dataset.listening="false";room.dataset.dictationState="idle";room.dataset.candidateSpeaking="false";
 $("dictate-answer").textContent="Use microphone";$("dictate-answer").setAttribute("aria-pressed","false");refreshControls();
}
function cancel(preserve=false){
 const s=session;if(s){s.cancelled=true;try{if(s.rec?.state==="recording")s.rec.stop()}catch{}release(s);}
 if(!preserve){draft=null;pending=null;}
}
async function upload(){
 if(!draft||draft.uploading||!hosted||!active())return;
 const d=draft;let submitted=false;d.uploading=true;room.dataset.saving="true";room.dataset.dictationState="stopping";refreshControls();
 display("Transcribing your answer...","stt");
 try{
  if(!d.stopped){await json(endpoint+"/voice/recording-stop",{index:d.index,idempotency_key:d.key,duration_ms:d.duration});d.stopped=true;}
  if(!hosted||draft!==d||!active())return;
  const form=new FormData();form.append("file",d.blob,"answer");form.append("index",String(d.index));form.append("duration_ms",String(d.duration));form.append("idempotency_key",d.key);
  const result=await fetch(endpoint+"/voice/transcribe",{method:"POST",body:form,cache:"no-store"}),value=await result.json().catch(()=>null);
  if(accessError(value?.error)){betaRequired(value.error);throw Error(accessMessage(value.error));}
  if(!result.ok)throw Error(typeof value?.detail==="string"?value.detail:"Transcription unavailable. Retry the microphone.");
  if(draft!==d||!hosted)return;
  if(!value?.text?.trim()||!value.pending_transcript_id)throw Error("No complete speech captured. Retry the microphone.");
  pending=value.pending_transcript_id;
  const answer=$("answer");answer.value=value.text.trim();answer.dispatchEvent(new Event("input"));
  window.dispatchEvent(new CustomEvent("ic:voice-captured",{detail:{text:answer.value,elapsedMs:value.duration_ms}}));
  window.dispatchEvent(new CustomEvent("ic:dictation-complete",{detail:{text:answer.value,elapsedMs:value.duration_ms}}));
  window.dispatchEvent(new CustomEvent("ic:live-caption",{detail:answer.value}));
  draft=null;room.dataset.saving="false";room.dataset.dictationState="idle";display(active()?"":"Captured answer is ready. Resume the call to submit.","stt",!active(),true);refreshControls();if(active()){submitted=true;$("answer-form").requestSubmit();}
 }catch(e){if(draft===d){display(e.message||"Transcription failed. Retry.","stt",true,true);}}
 finally{d.uploading=false;if(!submitted){room.dataset.saving="false";room.dataset.dictationState="idle";refreshControls();}}
}
function stopRecording(){
 const s=session;
 if(!s)return;
 if(!s.recording){
  s.cancelled=true;release(s);display("No speech captured. Retry microphone.","stt",true,true);return;
 }
 if(s.rec?.state==="recording"){s.duration=Math.max(1,Math.round(performance.now()-s.started));try{s.rec.stop();}catch{release(s);display("Recording interrupted. Retry microphone.","stt",true,true);}}
}
async function startRecording(){
 if(!hosted||session||draft||pending||!active()||room.dataset.muted==="true"||room.dataset.speaking==="true")return;
 const turns=window.icVoiceTurns,lease=turns?.acquire("dictation");
 if(!lease)return;
 const s={lease,frame:0,cancelled:false,recording:false,chunks:[],quiet:0,index:Number($("guest-progress").value),key:crypto.randomUUID()};
 session=s;
 try{
  s.stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true,channelCount:1},video:false});
  if(session!==s||s.cancelled||!hosted){release(s);return;}
  const ctx=unlock();if(ctx.state==="suspended")await ctx.resume();
  if(session!==s||s.cancelled||!hosted){release(s);return;}
  s.node=ctx.createMediaStreamSource(s.stream);s.analyser=ctx.createAnalyser();s.analyser.fftSize=256;s.node.connect(s.analyser);
  const samples=new Float32Array(s.analyser.fftSize);
  const mime=mediaMime();s.rec=mime?new MediaRecorder(s.stream,{mimeType:mime}):new MediaRecorder(s.stream);
  s.rec.ondataavailable=e=>{if(!s.cancelled&&e.data.size)s.chunks.push(e.data);};
  s.rec.onerror=()=>{s.cancelled=true;release(s);display("Recording interrupted. Retry microphone.","stt",true,true);};
  s.rec.onstop=async()=>{
   release(s);if(s.cancelled||!hosted||document.hidden)return;
   if(!s.chunks.length||s.duration<200){display("No speech captured. Retry microphone.","stt",true,true);return;}
   try{await s.turnAck;}catch{}
   if(s.cancelled||!hosted||document.hidden)return;
   const blob=new Blob(s.chunks,{type:s.rec.mimeType||"audio/webm"});
   s.chunks.length=0;if(blob.size>4194304){display("Recording is too large. Retry.","stt",true,true);return;}
   draft={blob,key:s.key,index:s.index,duration:s.duration,stopped:false,uploading:false};upload();
  };
  room.dataset.listening="true";room.dataset.dictationState="listening";$("dictate-answer").textContent="Stop recording";$("dictate-answer").setAttribute("aria-pressed","true");
  display("Your turn. Speak when ready.","stt",false,true);refreshControls();
  function meter(t){
   if(session!==s||s.cancelled)return;
   s.analyser.getFloatTimeDomainData(samples);let total=0;for(const x of samples)total+=x*x;const rms=Math.sqrt(total/samples.length),speaking=rms>.018;
   room.dataset.candidateSpeaking=String(speaking);
   if(speaking&&!s.recording){
    s.recording=true;s.started=performance.now();s.lastSpeech=t;s.turnAck=window.icStartHostedTurn?.();
    s.rec.start();room.dataset.hostedRecording="true";refreshControls();
   }
   if(s.recording&&speaking){s.lastSpeech=t;if(room.dataset.quietUntil!=="0")room.dataset.quietUntil="0";}
   if(s.recording&&!speaking){const until=String(s.lastSpeech+3000);if(room.dataset.quietUntil!==until)room.dataset.quietUntil=until;if(t-s.lastSpeech>=3000){stopRecording();return;}}
   s.frame=requestAnimationFrame(meter);
  }
  s.frame=requestAnimationFrame(meter);
 }catch{release(s);display("Microphone permission or recording unavailable. Retry microphone.","stt",true,true);}
}
async function browserFallback(){
 cancelWarmup();
 if(issueKind==="tts"){
  if(window.icChooseBrowserVoice?.()){display("Using a browser interviewer voice for this session.","tts");$("read-question").click();}
  else display("No browser voice is available. Retry hosted voice.","tts",true,false);
  return;
 }
 const local=window.ICLocalSpeech?await window.ICLocalSpeech.status().catch(()=>"unavailable"):"unavailable";
 if(local!=="available"){display("Browser voice captions are unavailable on this device. Retry hosted transcription.","stt",true,false);return;}
 try{await json(endpoint+"/voice/consent",{version:caps.consent_version,granted:false});}
 catch(e){display(e.message,"stt",true,true);return;}
 cancel();hosted=false;consented=false;
 if(isVoice(getPrefs().voice)&&!window.icChooseBrowserVoice?.()){display("Select an available browser interviewer voice.","tts",true);return;}
 display("Hosted voice unavailable - using browser voice for this session.");
 $("dictate-answer").disabled=false;if($("mute"))$("mute").disabled=false;
 if(active())$("dictate-answer").click();
}
async function revoke(){
 cancelWarmup();
 try{await json(endpoint+"/voice/consent",{version:caps.consent_version,granted:false});}
 catch(e){display(e.message,"stt",true,true);return;}
 const wasPending=!!pending;cancel();hosted=false;consented=false;
 if(wasPending)$("answer").value="";
 const local=window.ICLocalSpeech?await window.ICLocalSpeech.status().catch(()=>"unavailable"):"unavailable";
 if(isVoice(getPrefs().voice))window.icChooseBrowserVoice?.();
 if(local==="available"){display("Hosted voice stopped. You can continue using browser speech.","stt");$("dictate-answer").disabled=false;if(active())$("dictate-answer").click();}
 else display("Hosted voice permission withdrawn. Saved answers remain. Retry hosted voice with new consent or end the interview.","stt",true);
}
async function retryMic(){if(!active()){display("Resume the call before retrying your microphone or captured answer.","stt",true,true);return;}if(draft)await upload();else if(pending) $("answer-form").requestSubmit();else if(!hosted&&setupReady()){if(await beginChoice()==="hosted")startRecording();}else startRecording();}
if(room){
 $("cloud-revoke-voice")?.addEventListener("click",revoke);
 $("cloud-retry")?.addEventListener("click",async()=>{if(issueKind==="tts")$("read-question").click();else await retryMic();});
 $("cloud-browser")?.addEventListener("click",browserFallback);
 $("dictate-answer")?.addEventListener("click",e=>{if(!hosted)return;e.stopImmediatePropagation();if(session)stopRecording();else if(draft)upload();else if(!pending)startRecording();},true);
 $("send-turn")?.addEventListener("click",e=>{if(!hosted)return;e.stopImmediatePropagation();if(session)stopRecording();else if(draft)upload();else if(pending)$("answer-form").requestSubmit();},true);
 $("mute")?.addEventListener("click",e=>{if(!hosted)return;e.stopImmediatePropagation();const muted=room.dataset.muted!=="true";room.dataset.muted=String(muted);$("mute").textContent=muted?"Unmute":"Mute";$("mute").setAttribute("aria-pressed",String(muted));if(muted)cancel();else startRecording();},true);
 window.addEventListener("ic:turn-timeout",e=>{if(!hosted)return;e.stopImmediatePropagation();if(session?.recording)stopRecording();else if(!draft&&!pending){cancel();window.dispatchEvent(new Event("ic:skip-turn"));}},true);
 window.addEventListener("ic:room-state",refreshControls);
 window.addEventListener("ic:spoken",refreshControls,true);
 window.addEventListener("ic:voice-suspend",()=>{cancelWarmup();if(hosted){cancel(room.dataset.recovering==="true"&&!document.hidden);display("Voice paused. Retry microphone after resuming.","stt",true,true);}});
 window.addEventListener("ic:answer-saved",()=>{pending=null;draft=null;refreshControls();});
 window.addEventListener("pagehide",()=>{cancelWarmup();cancel();context?.close().catch(()=>{});});
}
window.ICCloudVoice={betaRequired,capabilities:capability,setupReady,isVoice,voiceInfo,unlock,beginChoice,
 usingHosted:()=>hosted,hasUnsent:()=>!!(draft||pending),pendingId:()=>pending,preview,speak,prefetchNext,ttsFailure,retryMic,consented:()=>consented};
capability();
})();
