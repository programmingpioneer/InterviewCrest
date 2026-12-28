(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),mic=document.querySelector("#mic-toggle");
 const notice=document.querySelector("#device-status"),meter=document.querySelector("#mic-level"),turns=window.icVoiceTurns;
 if(!turns)return;
 let stream=null,audio=null,frame=0,lease=null,timer=0,micTested=false;
 function tested(on){micTested=on;mic.dataset.tested=String(on);window.dispatchEvent(new Event('ic:mic-test'));}
 window.ICMicCheck={ready:()=>micTested};
 const supported=typeof navigator.mediaDevices?.getUserMedia==="function"&&typeof AudioContext==="function";
 function stop(message){
  notice.classList.remove("device-problem");
  const old=lease;lease=null;clearTimeout(timer);cancelAnimationFrame(frame);
  stream?.getTracks().forEach(t=>t.stop());stream=null;
  const ctx=audio;audio=null;if(ctx)ctx.close().catch(()=>{});
  meter.value=0;mic.disabled=!supported;(mic.querySelector('[data-device-label]')||mic).textContent="Test microphone";mic.setAttribute("aria-pressed","false");
  turns.release(old);notice.textContent=micTested&&/^(Microphone off|Microphone test stopped|Microphone test finished)/.test(message)?"Microphone tested. It reconnects in the interview.":message;
 }
 mic.addEventListener("click",async()=>{
  notice.classList.remove("device-problem");
  if(lease){stop("Microphone test stopped.");return;}
  if(!supported||document.hidden||stage.dataset.audioSuspended==="true")return;
  const owned=turns.acquire("microphone");
  if(!owned){notice.textContent="Stop the current audio operation first.";return;}
  tested(false);lease=owned;(mic.querySelector('[data-device-label]')||mic).textContent="Cancel mic setup";notice.textContent="Requesting local microphone...";
  timer=setTimeout(()=>{if(lease===owned)stop("Microphone setup timed out. Allow microphone access and try again.");},15000);
  try{
   const candidate=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
   if(!turns.owns(owned)){candidate.getTracks().forEach(t=>t.stop());return;}
   stream=candidate;
   candidate.getTracks().forEach(t=>t.addEventListener("ended",()=>{if(lease===owned){tested(false);stop("Microphone disconnected.");}}));
   const ctx=new AudioContext();audio=ctx;await ctx.resume();
   if(!turns.owns(owned))return;
   const analyser=ctx.createAnalyser();analyser.fftSize=1024;ctx.createMediaStreamSource(candidate).connect(analyser);
   const samples=new Uint8Array(analyser.fftSize);
   function tick(){if(!turns.owns(owned))return;analyser.getByteTimeDomainData(samples);meter.value=Math.min(1,Math.sqrt(samples.reduce((s,v)=>s+((v-128)/128)**2,0)/samples.length)*4);frame=requestAnimationFrame(tick);}
   clearTimeout(timer);timer=setTimeout(()=>{if(lease===owned)stop("Microphone test finished.");},30000);
   tested(candidate.getAudioTracks().some(t=>t.readyState==="live")&&ctx.state==="running");tick();(mic.querySelector('[data-device-label]')||mic).textContent="Stop mic test";mic.setAttribute("aria-pressed","true");
   notice.textContent="Microphone connected. Speak to check the level.";
  }catch(error){if(lease===owned){
    stop(window.ICErrors?.media("microphone",error?.name)||(error?.name==="NotAllowedError"||error?.name==="SecurityError"?"Microphone access denied. Allow it in browser site settings and try again.":error?.name==="NotFoundError"?"No microphone detected. Connect a microphone and try again.":error?.name==="NotReadableError"?"Microphone could not start. Close other audio apps and try again.":"Microphone unavailable. Check browser permissions and try again."));
    tested(false);notice.classList.add("device-problem");
    const help=stage.querySelector(".ic-permission");
    if(help)help.open=true;
   }}
 });
 if(!supported){mic.disabled=true;notice.textContent="Local microphone test unavailable. Check browser support and permissions.";}
 window.addEventListener("ic:voice-suspend",()=>stop("Microphone off."));
})();
