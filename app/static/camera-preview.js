/* Local camera only. New guest interviews require a successful preview;
   historical rooms retain their original optional controls. No video upload. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),video=document.querySelector("#camera-preview"),button=document.querySelector("#camera-toggle"),status=document.querySelector("#camera-status");
 if(!stage||!video||!status)return;
 const frame=document.getElementById("camera-frame");
 const required=stage.dataset.cameraRequired==="true",room=!!stage.dataset.guest,tip=document.querySelector("#ic-camera-tip"),devices=navigator.mediaDevices;
 let epoch=0,stream=null,pending=null,resolvePending=null,timer=0,lightTimer=0,frameHandle=0,frames=0;
 const geo=window.ICVisionGeometry,freeze=geo?.frameWatchdog(5000),picker=document.getElementById("camera-select");
 const defaultButton=document.getElementById("camera-default-retry");
 const read=key=>{try{return JSON.parse(sessionStorage.getItem(key)||"null")}catch{return null}};
 const write=(key,value)=>{try{sessionStorage.setItem(key,JSON.stringify(value))}catch{}};
 let choice=room?geo?.sessionCameraChoice(read("ic:camera-device-session"),stage.dataset.guest):geo?.normalizeCameraChoice(read("ic:camera-device-draft"));choice=choice||"default";
 let knownDevices=new Map(),enumerated=false,refreshEpoch=0,quality=null,lastQualityFrame=0,lastQualityTime=0;
 const lightCanvas=document.createElement("canvas");lightCanvas.width=24;lightCanvas.height=16;
 const lightContext=lightCanvas.getContext("2d",{willReadFrequently:true});
 const lowDevice=(navigator.deviceMemory&&navigator.deviceMemory<=2)||(navigator.hardwareConcurrency&&navigator.hardwareConcurrency<=2);
 const constraints=(low)=>geo?geo.cameraConstraints(low,choice):{facingMode:{ideal:"user"},width:{ideal:640},height:{ideal:480}};
 function fillPicker(){
  if(!picker)return;
  const items=[["default","System camera"]];
  if(matchMedia("(pointer: coarse)").matches||["front","rear"].includes(choice)){items.push(["front","Front camera"],["rear","Rear camera"])}
  for(const [key,name] of knownDevices)items.push([key,name]);
  if(!items.some(([key])=>key===choice))items.push([choice,"Previously selected camera"]);
  picker.replaceChildren(...items.map(([value,name])=>{const option=document.createElement("option");option.value=value;option.textContent=name;return option}));
  picker.value=choice;
 }
 async function refreshDevices(){
  if(!picker||!enumerated||!devices?.enumerateDevices)return;
  const owned=++refreshEpoch;
  try{const list=await devices.enumerateDevices();if(owned!==refreshEpoch)return;
   knownDevices=new Map();let index=0;for(const device of list){if(device.kind!=="videoinput"||!device.deviceId)continue;const value="device:"+device.deviceId;if(geo?.normalizeCameraChoice(value)!==value)continue;knownDevices.set(value,device.label||"Camera "+(++index));}
   fillPicker();
  }catch{}
 }
 function resetQuality(){quality=geo?.createQualityMonitor(!!lowDevice);lastQualityFrame=frames;lastQualityTime=performance.now()}
 async function adaptQuality(track,owned){
  if(typeof track?.applyConstraints!=="function")return;
  try{
   const settings=track.getSettings?.()||{};if(Math.max(settings.width||0,settings.height||0)<=640&&settings.width)return;
   // Only adjust capture size/rate, never change the chosen physical device.
   const {width,height,frameRate}=geo.cameraConstraints(true);
   await track.applyConstraints({width,height,frameRate});
   if(epoch===owned&&live()){const actual=track.getSettings?.()||{};status.textContent="Camera optimized for smoother calls"+(actual.width&&actual.height?" ("+actual.width+" × "+actual.height+")":"")+". Preview stays local."}
  }catch{} // The healthy stream stays connected if constraints are unsupported.
 }
 fillPicker();
 picker?.addEventListener("change",()=>{const next=geo?.normalizeCameraChoice(picker.value)||"default";if(next===choice)return;const wasActive=!!(stream||pending);choice=next;write("ic:camera-device-draft",choice);if(wasActive){stop("Switching camera...");ensure()}else status.textContent="Camera selected. Test camera to continue."});
 defaultButton?.addEventListener("click",()=>{choice="default";defaultButton.hidden=true;stop("Retrying default camera...");ensure()});
 devices?.addEventListener?.("devicechange",refreshDevices);
 function trackFrames(owned){
  if(typeof video.requestVideoFrameCallback!=="function")return;
  const next=()=>{if(epoch!==owned||!stream)return;frames++;frameHandle=video.requestVideoFrameCallback(next)};
  frameHandle=video.requestVideoFrameCallback(next);
 }
 const label=text=>{if(button)(button.querySelector("[data-device-label]")||button).textContent=text};
 const live=()=>Boolean(stream?.getVideoTracks().some(t=>t.readyState==="live")&&!video.hidden&&video.readyState>=2&&video.videoWidth>0);
 function checkLight(){
  if(document.hidden||!stream){freeze?.reset();quality?.reset();lastQualityFrame=frames;lastQualityTime=performance.now();window.ICCameraLook?.reset();return;}
  if(freeze?.observe(typeof video.requestVideoFrameCallback==="function"?frames:video.currentTime,performance.now())){
   lost("Camera preview stopped updating. Retry camera to reconnect.");return;
  }
  if(live()&&typeof video.requestVideoFrameCallback==="function"){
   const now=performance.now(),span=now-lastQualityTime,delta=frames-lastQualityFrame;
   if(quality?.observe(delta,span))adaptQuality(stream.getVideoTracks()[0],epoch);
   lastQualityFrame=frames;lastQualityTime=now;
  }
  if(!tip||!live()){window.ICCameraLook?.reset();return;}
  try{if(!lightContext)return;lightContext.drawImage(video,0,0,24,16);const bytes=lightContext.getImageData(0,0,24,16).data;lightContext.clearRect(0,0,24,16);const observed=window.ICCameraLook?.observe(bytes),light=observed?.light||"unknown",motion=observed?.motion;if(stage.dataset.cameraLight!==light)stage.dataset.cameraLight=light;if(window.ICFaceCamera){window.ICFaceCamera.guidance(light,motion);}else{const guidance=light==="dim"?"Lighting is dim. Face a soft light.":light==="bright"?"Lighting is bright. Reduce glare.":motion==="movement"?"Keep the camera steady.":"";if(tip.textContent!==guidance)tip.textContent=guidance;tip.hidden=!guidance;}}catch{}
 }
 function settle(ok){const done=resolvePending;resolvePending=null;pending=null;button?.setAttribute("aria-busy","false");done?.(ok)}
 function state(on){stage.dataset.cameraReady=String(on);if(button)button.setAttribute("aria-pressed",String(on));window.dispatchEvent(new Event("ic:camera-state"))}
 function stop(message,problem=false){
  epoch++;clearTimeout(timer);clearInterval(lightTimer);quality?.reset();if(defaultButton)defaultButton.hidden=!(problem&&room&&choice!=="default");if(frameHandle)video.cancelVideoFrameCallback?.(frameHandle);frameHandle=frames=0;freeze?.reset();delete stage.dataset.cameraLight;delete stage.dataset.cameraOrientation;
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
  status.classList.remove("device-problem");label("Checking camera...");if(button){button.disabled=required;button.setAttribute("aria-busy","true");}
  status.textContent="Requesting camera permission...";if(defaultButton)defaultButton.hidden=true;
  timer=setTimeout(()=>{if(epoch===owned)stop("Camera setup timed out. Allow camera access and retry.",true)},15000);
  (async()=>{
   try{
    let candidate;
    try{candidate=await devices.getUserMedia({video:constraints(lowDevice),audio:false})}
    catch(err){if(!geo||lowDevice||err?.name!=="OverconstrainedError"||epoch!==owned)throw err;candidate=await devices.getUserMedia({video:constraints(true),audio:false})}
    if(epoch!==owned||document.hidden){candidate.getTracks().forEach(t=>t.stop());if(epoch===owned)stop("Camera stopped. Retry when ready.");return}
    stream=candidate;
    if(!stream.getVideoTracks().some(t=>t.readyState==="live")){stop("No live camera track. Connect a camera and retry.",true);return}
    stream.getVideoTracks().forEach(track=>track.addEventListener("ended",()=>{if(epoch===owned)lost("Camera disconnected. Reconnect and resume the interview.")}));
    video.muted=true;video.defaultMuted=true;video.playsInline=true;video.srcObject=stream;const settings=stream.getVideoTracks()[0]?.getSettings?.()||{};video.dataset.cameraFacing=settings.facingMode==="environment"||choice==="rear"?"rear":"front";video.hidden=false;if(frame)frame.hidden=false;
    await video.play();
    if(epoch!==owned)return;
    if(!live()){stop("Camera preview could not start. Check your device and retry.",true);return}
    clearTimeout(timer);stage.dataset.cameraOrientation=video.videoHeight>video.videoWidth?"portrait":"landscape";
    label(required?"Camera tested":"Disable camera");if(button)button.disabled=false;
    state(true);freeze?.reset();trackFrames(owned);resetQuality();enumerated=true;refreshDevices();status.textContent="Camera ready. Preview stays on this device.";
    if(tip||freeze){checkLight();lightTimer=setInterval(checkLight,1600)}
    settle(true);
   }catch(error){
    if(epoch!==owned)return;
    const reason=error?.name;
    if(choice!=="default"&&["OverconstrainedError","NotFoundError"].includes(reason)){stop("Selected camera unavailable. Choose another camera or retry the default.",true);return}
    stop(window.ICErrors?.media("camera",reason)||(reason==="NotAllowedError"||reason==="SecurityError"?"Camera permission denied. Allow access in browser site settings and retry.":reason==="NotReadableError"||reason==="AbortError"?"Camera could not start. Close other camera apps and retry.":reason==="NotFoundError"?"No camera detected. Connect a camera and retry.":"Camera unavailable. Check permissions and retry."),true);
   }
  })();
  return result
 }
 state(false);
 if(button)button.addEventListener("click",()=>{if(!required&&(stream||pending)){stop("Camera off. No video saved.");return}if(required&&live()){status.textContent="Camera test passed. Ready for your interview.";return}ensure()});
 if(required){
  window.ICCamera={ensure,ready:live,stop,persistForSession(id){if(!room&&typeof id==="string"&&id.length<=128)write("ic:camera-device-session",{id,choice})}};
  if(room){
   // This flag is only set after the user explicitly tested the camera and submitted Configure.
   try{if(sessionStorage.getItem("ic:camera-session")===stage.dataset.guest)ensure()}catch{}
  }
 }
 if(!devices?.getUserMedia)stop("Camera unavailable in this browser. Check device support.",true);
 window.addEventListener("ic:voice-suspend",()=>stop(required?(room?"Camera inactive. Retry to reconnect.":"Camera stopped. Test again to continue."):"Camera off while call is inactive."));
 if(freeze)document.addEventListener("visibilitychange",()=>freeze.reset());
 window.addEventListener("pagehide",()=>{devices?.removeEventListener?.("devicechange",refreshDevices);stop("Camera stopped.")});
})();
