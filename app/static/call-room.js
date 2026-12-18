(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),mic=document.querySelector("#mic-toggle");
 const notice=document.querySelector("#device-status"),meter=document.querySelector("#mic-level"),turns=window.icVoiceTurns;
 if(!turns)return;
 let stream=null,audio=null,frame=0,lease=null,timer=0;
 const supported=typeof navigator.mediaDevices?.getUserMedia==="function"&&typeof AudioContext==="function";
 function stop(message){
  const old=lease;lease=null;clearTimeout(timer);cancelAnimationFrame(frame);
  stream?.getTracks().forEach(t=>t.stop());stream=null;
  const ctx=audio;audio=null;if(ctx)ctx.close().catch(()=>{});
  meter.value=0;mic.disabled=!supported;mic.textContent="Test microphone";mic.setAttribute("aria-pressed","false");
  turns.release(old);notice.textContent=message;
 }
 mic.addEventListener("click",async()=>{
  if(lease){stop("Microphone test stopped.");return;}
  if(!supported||document.hidden||stage.dataset.audioSuspended==="true")return;
  const owned=turns.acquire("microphone");
  if(!owned){notice.textContent="Stop the current audio operation first.";return;}
  lease=owned;mic.textContent="Cancel mic setup";notice.textContent="Requesting local microphone...";
  timer=setTimeout(()=>{if(lease===owned)stop("Microphone setup timed out. Try again or type your answer.");},15000);
  try{
   const candidate=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
   if(!turns.owns(owned)){candidate.getTracks().forEach(t=>t.stop());return;}
   stream=candidate;
   candidate.getTracks().forEach(t=>t.addEventListener("ended",()=>{if(lease===owned)stop("Microphone disconnected.");}));
   const ctx=new AudioContext();audio=ctx;await ctx.resume();
   if(!turns.owns(owned))return;
   const analyser=ctx.createAnalyser();analyser.fftSize=1024;ctx.createMediaStreamSource(candidate).connect(analyser);
   const samples=new Uint8Array(analyser.fftSize);
   function tick(){if(!turns.owns(owned))return;analyser.getByteTimeDomainData(samples);meter.value=Math.min(1,Math.sqrt(samples.reduce((s,v)=>s+((v-128)/128)**2,0)/samples.length)*4);frame=requestAnimationFrame(tick);}
   clearTimeout(timer);timer=setTimeout(()=>{if(lease===owned)stop("Microphone test finished.");},30000);
   tick();mic.textContent="Stop mic test";mic.setAttribute("aria-pressed","true");
   notice.textContent="Local microphone level only. No audio is recorded or uploaded.";
  }catch{if(lease===owned)stop("Microphone unavailable or permission denied.");}
 });
 if(!supported){mic.disabled=true;notice.textContent="Local microphone test unavailable. Text practice remains available.";}
 window.addEventListener("ic:voice-suspend",()=>stop("Microphone off."));
})();
