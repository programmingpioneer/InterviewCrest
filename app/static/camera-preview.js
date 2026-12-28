/* Local camera only. New guest interviews require a successful preview;
   historical rooms retain their original optional controls. No video upload. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),video=document.querySelector("#camera-preview"),button=document.querySelector("#camera-toggle"),status=document.querySelector("#camera-status");
 if(!stage||!video||!status)return;
 const frame=document.getElementById("camera-frame");
 const required=stage.dataset.cameraRequired==="true",room=!!stage.dataset.guest,tip=document.querySelector("#ic-camera-tip"),devices=navigator.mediaDevices;
 let epoch=0,stream=null,pending=null,resolvePending=null,timer=0,lightTimer=0;
 const label=text=>{if(button)(button.querySelector("[data-device-label]")||button).textContent=text};
 const live=()=>Boolean(stream?.getVideoTracks().some(t=>t.readyState==="live")&&!video.hidden&&video.readyState>=2&&video.videoWidth>0);
 function checkLight(){
  if(!tip||!live()||document.hidden){window.ICCameraLook?.reset();return;}
  try{const c=document.createElement("canvas");c.width=24;c.height=16;const ctx=c.getContext("2d",{willReadFrequently:true});ctx.drawImage(video,0,0,c.width,c.height);const bytes=ctx.getImageData(0,0,c.width,c.height).data;let sum=0;for(let i=0;i<bytes.length;i+=4)sum+=.2126*bytes[i]+.7152*bytes[i+1]+.0722*bytes[i+2];const avg=sum/(bytes.length/4);const light=avg<55?"dim":avg>215?"bright":"moderate";stage.dataset.cameraLight=light;const motion=window.ICCameraLook?.observe(bytes);if(window.ICFaceCamera){window.ICFaceCamera.guidance(light,motion);}else{const guidance=light==="dim"?"Lighting is dim. Face a soft light.":light==="bright"?"Lighting is bright. Reduce glare.":motion==="movement"?"Keep the camera steady.":"";if(tip.textContent!==guidance)tip.textContent=guidance;tip.hidden=!guidance;}}catch{}
 }
 function settle(ok){const done=resolvePending;resolvePending=null;pending=null;done?.(ok)}
 function state(on){stage.dataset.cameraReady=String(on);if(button)button.setAttribute("aria-pressed",String(on));window.dispatchEvent(new Event("ic:camera-state"))}
 function stop(message,problem=false){
  epoch++;clearTimeout(timer);clearInterval(lightTimer);delete stage.dataset.cameraLight;delete stage.dataset.cameraOrientation;
  stream?.getTracks().forEach(t=>t.stop());stream=null;video.srcObject=null;video.hidden=true;if(frame)frame.hidden=true;settle(false);state(false);
  window.ICCameraLook?.reset();
  if(tip){tip.textContent="";tip.hidden=true;}
  label(required?"Test camera":"Enable camera");if(button)button.disabled=!devices?.getUserMedia;
  status.classList.toggle("device-problem",problem);status.textContent=message;
 }
 function lost(message){
  stop(message,true);
  if(required&&room&&stage.dataset.callState==="active")window.dispatchEvent(new Event("ic:camera-lost"));
 }
 function ensure(){
  if(live())return Promise.resolve(true);
  if(pending)return pending;
  if(!devices?.getUserMedia||document.hidden){stop("Camera unavailable. Allow access in browser settings or use a supported device.",true);return Promise.resolve(false)}
  if(!required&&stage.dataset.audioSuspended==="true")return Promise.resolve(false);
  const owned=++epoch;const result=new Promise(resolve=>{resolvePending=resolve});pending=result;
  status.classList.remove("device-problem");label("Checking camera...");if(button)button.disabled=required;
  status.textContent="Requesting camera permission...";
  timer=setTimeout(()=>{if(epoch===owned)stop("Camera setup timed out. Allow camera access and retry.",true)},15000);
  (async()=>{
   try{
    const candidate=await devices.getUserMedia({video:{facingMode:{ideal:"user"},width:{ideal:640},height:{ideal:480}},audio:false});
    if(epoch!==owned||document.hidden){candidate.getTracks().forEach(t=>t.stop());if(epoch===owned)stop("Camera stopped. Retry when ready.");return}
    stream=candidate;
    if(!stream.getVideoTracks().some(t=>t.readyState==="live")){stop("No live camera track. Connect a camera and retry.",true);return}
    stream.getVideoTracks().forEach(track=>track.addEventListener("ended",()=>{if(epoch===owned)lost("Camera disconnected. Reconnect and resume the interview.")}));
    video.muted=true;video.defaultMuted=true;video.playsInline=true;video.srcObject=stream;video.hidden=false;if(frame)frame.hidden=false;
    await video.play();
    if(epoch!==owned)return;
    if(!live()){stop("Camera preview could not start. Check your device and retry.",true);return}
    clearTimeout(timer);stage.dataset.cameraOrientation=video.videoHeight>video.videoWidth?"portrait":"landscape";
    label(required?"Camera tested":"Disable camera");if(button)button.disabled=false;
    state(true);status.textContent="Camera ready. Preview stays on this device.";
    if(tip){checkLight();lightTimer=setInterval(checkLight,1600)}
    settle(true);
   }catch(error){
    if(epoch!==owned)return;
    const reason=error?.name;
    stop(window.ICErrors?.media("camera",reason)||(reason==="NotAllowedError"||reason==="SecurityError"?"Camera permission denied. Allow access in browser site settings and retry.":reason==="NotReadableError"||reason==="AbortError"?"Camera could not start. Close other camera apps and retry.":reason==="NotFoundError"?"No camera detected. Connect a camera and retry.":"Camera unavailable. Check permissions and retry."),true);
   }
  })();
  return result
 }
 state(false);
 if(button)button.addEventListener("click",()=>{if(!required&&(stream||pending)){stop("Camera off. No video saved.");return}if(required&&live()){status.textContent="Camera test passed. Ready for your interview.";return}ensure()});
 if(required){
  window.ICCamera={ensure,ready:live,stop};
  if(room){
   // This flag is only set after the user explicitly tested the camera and submitted Configure.
   try{if(sessionStorage.getItem("ic:camera-session")===stage.dataset.guest)ensure()}catch{}
  }
 }
 if(!devices?.getUserMedia)stop("Camera unavailable in this browser. Check device support.",true);
 window.addEventListener("ic:voice-suspend",()=>stop(required?(room?"Camera inactive. Retry to reconnect.":"Camera stopped. Test again to continue."):"Camera off while call is inactive."));
 window.addEventListener("pagehide",()=>stop("Camera stopped."));
})();
