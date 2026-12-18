/* Optional local camera preview; no recording, face analysis or network. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),video=document.querySelector("#camera-preview");
 const button=document.querySelector("#camera-toggle"),status=document.querySelector("#camera-status");
 const devices=navigator.mediaDevices;
 let epoch=0,stream=null,pending=false,timer=0;
 function stop(message){
  epoch++;clearTimeout(timer);pending=false;
  stream?.getTracks().forEach(t=>t.stop());stream=null;
  video.srcObject=null;video.hidden=true;
  button.textContent="Enable camera";button.setAttribute("aria-pressed","false");
  status.textContent=message;
 }
 if(!devices||typeof devices.getUserMedia!=="function"){
  button.disabled=true;status.textContent="Camera unavailable in this browser. Continue without it.";return;
 }
 button.addEventListener("click",async()=>{
  if(stream||pending){stop("Camera off. No video saved.");return;}
  if(document.hidden||stage.dataset.audioSuspended==="true"){status.textContent="Resume the call before enabling camera.";return;}
  const owned=++epoch;pending=true;button.textContent="Cancel camera setup";
  status.textContent="Requesting camera permission...";
  timer=setTimeout(()=>{if(epoch===owned)stop("Camera setup timed out. Try again or continue without camera.");},15000);
  try{
   const candidate=await devices.getUserMedia({video:{width:{ideal:640},height:{ideal:480}},audio:false});
   if(epoch!==owned||document.hidden||stage.dataset.audioSuspended==="true"){
    candidate.getTracks().forEach(t=>t.stop());return;
   }
   stream=candidate;
   const tracks=stream.getVideoTracks();
   if(!tracks.some(t=>t.readyState==="live")){stop("No live camera track. Continue without camera.");return;}
   tracks.forEach(track=>track.addEventListener("ended",()=>{if(epoch===owned)stop("Camera disconnected. Continue without camera or enable it again.");}));
   video.srcObject=stream;
   await video.play();
   if(epoch!==owned)return;
   clearTimeout(timer);pending=false;video.hidden=false;
   button.textContent="Disable camera";button.setAttribute("aria-pressed","true");
   status.textContent="Camera on. Preview remains on this device.";
  }catch{
   if(epoch===owned)stop("Camera unavailable or permission denied. Continue without camera or check browser permissions.");
  }
 });
 window.addEventListener("ic:voice-suspend",()=>stop("Camera off while call is inactive."));
 window.addEventListener("pagehide",()=>stop("Camera off."));
})();
