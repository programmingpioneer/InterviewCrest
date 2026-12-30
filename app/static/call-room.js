(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),mic=document.querySelector("#mic-toggle");
 const notice=document.querySelector("#device-status"),meter=document.querySelector("#mic-level"),turns=window.icVoiceTurns;
 if(!turns)return;
 let stream=null,audio=null,frame=0,lease=null,timer=0,micTested=false,micSource=null,noiseWorker=null,noiseNode=null,noiseGain=null,noiseTimer=0,noiseEpoch=0;
 const noiseButton=document.getElementById("noise-check"),noiseStatus=document.getElementById("noise-status");
 const noiseText=message=>{if(noiseStatus&&noiseStatus.textContent!==message)noiseStatus.textContent=message};
 const phase=value=>{if(noiseStatus)noiseStatus.dataset.noisePhase=value};
 function endNoise(message){
  noiseEpoch++;clearTimeout(noiseTimer);noiseWorker?.terminate();noiseWorker=null;
  if(noiseNode){noiseNode.port.onmessage=null;try{micSource?.disconnect(noiseNode)}catch{}try{noiseNode.disconnect()}catch{}}noiseNode=null;
  try{noiseGain?.disconnect()}catch{}noiseGain=null;
  if(noiseButton)noiseButton.disabled=!stream||!lease;
  if(message)noiseText(message);
 }
 noiseButton?.addEventListener("click",()=>{
  if(!stream||!audio||!micSource||!lease||noiseWorker)return;
  if(typeof Worker!=="function"||!audio.audioWorklet||typeof AudioWorkletNode!=="function"||navigator.connection?.saveData||(navigator.deviceMemory&&navigator.deviceMemory<=2)||(navigator.hardwareConcurrency&&navigator.hardwareConcurrency<=2)){phase("unsupported");noiseText("Noise check unavailable on this device. Use the microphone level.");return}
  const owned=++noiseEpoch,ctx=audio;noiseButton.disabled=true;phase("loading");noiseText("Loading optional local noise check...");
  const fail=()=>{if(owned===noiseEpoch){phase("unavailable-"+(noiseStatus?.dataset.noisePhase||"unknown"));endNoise("Noise check unavailable. Your microphone still works.")}};
  try{
   noiseWorker=new Worker("/v2-static/ambient-audio/worker.js?v=1");
   noiseTimer=setTimeout(fail,15000);
   noiseWorker.onerror=fail;
   noiseWorker.onmessage=async({data:d})=>{
    if(owned!==noiseEpoch||!lease||audio!==ctx)return;
    if(d.kind==="failed"){fail();return}
    if(d.kind==="ready"){
     phase("worklet");try{
      await ctx.audioWorklet.addModule("/v2-static/ambient-audio/sample-worklet.js?v=1");
      if(owned!==noiseEpoch||!lease||audio!==ctx)return;
      phase("sampling");noiseText("Stay quiet for two seconds...");
      noiseNode=new AudioWorkletNode(ctx,"ic-noise-sample");noiseGain=ctx.createGain();noiseGain.gain.value=0;
      noiseNode.port.onmessage=({data:sample})=>{
       if(owned!==noiseEpoch||!noiseWorker||!lease)return;
       noiseNode.port.onmessage=null;try{micSource?.disconnect(noiseNode);noiseNode.disconnect();noiseGain.disconnect()}catch{}
       phase("classifying");noiseText("Checking sound locally...");
       if(sample.samples instanceof Float32Array)noiseWorker.postMessage({kind:"check",samples:sample.samples,rate:sample.rate},[sample.samples.buffer]);else fail();
      };
      micSource.connect(noiseNode);noiseNode.connect(noiseGain);noiseGain.connect(ctx.destination);
     }catch{fail()}
    }else if(d.kind==="result"){
      const messages={quiet:"No obvious background noise detected.",noise:"Background noise detected. Try a quieter spot.",speech:"Speech detected. Stay quiet and try again.",uncertain:"Sound check uncertain. Try again in a quiet moment."};
      phase("complete");endNoise(messages[d.state]||"Noise check unavailable. Your microphone still works.");
    }
   };
   noiseWorker.postMessage({kind:"init"});
  }catch{fail()}
 });
 function tested(on){micTested=on;mic.dataset.tested=String(on);window.dispatchEvent(new Event('ic:mic-test'));}
 window.ICMicCheck={ready:()=>micTested};
 const supported=typeof navigator.mediaDevices?.getUserMedia==="function"&&typeof AudioContext==="function";
 function stop(message){
  notice.classList.remove("device-problem");
  const old=lease;lease=null;clearTimeout(timer);cancelAnimationFrame(frame);endNoise(noiseWorker?"Noise check stopped. Test microphone to retry.":null);micSource=null;if(noiseButton)noiseButton.disabled=true;
  stream?.getTracks().forEach(t=>t.stop());stream=null;
  const ctx=audio;audio=null;if(ctx)ctx.close().catch(()=>{});
  meter.value=0;mic.setAttribute("aria-busy","false");mic.disabled=!supported;(mic.querySelector('[data-device-label]')||mic).textContent="Test microphone";mic.setAttribute("aria-pressed","false");
  turns.release(old);notice.textContent=micTested&&/^(Microphone off|Microphone test stopped|Microphone test finished)/.test(message)?"Microphone tested. It reconnects in the interview.":message;
 }
 mic.addEventListener("click",async()=>{
  notice.classList.remove("device-problem");
  if(lease){stop("Microphone test stopped.");return;}
  if(!supported||document.hidden||stage.dataset.audioSuspended==="true")return;
  const owned=turns.acquire("microphone");
  if(!owned){notice.textContent="Stop the current audio operation first.";return;}
  tested(false);lease=owned;mic.setAttribute("aria-busy","true");(mic.querySelector('[data-device-label]')||mic).textContent="Cancel mic setup";notice.textContent="Requesting local microphone...";
  timer=setTimeout(()=>{if(lease===owned)stop("Microphone setup timed out. Allow microphone access and try again.");},15000);
  try{
   const candidate=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
   if(!turns.owns(owned)){candidate.getTracks().forEach(t=>t.stop());return;}
   stream=candidate;
   candidate.getTracks().forEach(t=>t.addEventListener("ended",()=>{if(lease===owned){tested(false);stop("Microphone disconnected.");}}));
   const ctx=new AudioContext();audio=ctx;await ctx.resume();
   if(!turns.owns(owned))return;
   const analyser=ctx.createAnalyser();analyser.fftSize=1024;micSource=ctx.createMediaStreamSource(candidate);micSource.connect(analyser);
   const samples=new Uint8Array(analyser.fftSize);
   function tick(){if(!turns.owns(owned))return;analyser.getByteTimeDomainData(samples);meter.value=Math.min(1,Math.sqrt(samples.reduce((s,v)=>s+((v-128)/128)**2,0)/samples.length)*4);frame=requestAnimationFrame(tick);}
   clearTimeout(timer);timer=setTimeout(()=>{if(lease===owned)stop("Microphone test finished.");},30000);
   tested(candidate.getAudioTracks().some(t=>t.readyState==="live")&&ctx.state==="running");mic.setAttribute("aria-busy","false");tick();(mic.querySelector('[data-device-label]')||mic).textContent="Stop mic test";mic.setAttribute("aria-pressed","true");
   notice.textContent="Microphone connected. Speak to check the level.";if(noiseButton)noiseButton.disabled=false;noiseText("Optional: check background noise while staying quiet.");
  }catch(error){if(lease===owned){
    stop(window.ICErrors?.media("microphone",error?.name)||(error?.name==="NotAllowedError"||error?.name==="SecurityError"?"Microphone access denied. Allow it in browser site settings and try again.":error?.name==="NotFoundError"?"No microphone detected. Connect a microphone and try again.":error?.name==="NotReadableError"?"Microphone could not start. Close other audio apps and try again.":"Microphone unavailable. Check browser permissions and try again."));
    tested(false);notice.classList.add("device-problem");
    const help=stage.querySelector(".ic-permission");
    if(help)help.open=true;
   }}
 });
 if(!supported){mic.disabled=true;notice.textContent="Local microphone test unavailable. Check browser support and permissions.";}
 window.addEventListener("ic:voice-suspend",()=>stop("Microphone off."));window.addEventListener("pagehide",()=>stop("Microphone off."),{once:true});
})();
