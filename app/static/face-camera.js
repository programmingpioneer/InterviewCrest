/* Local preview only. Raw camera is the device-check source, never uploaded.
   MediaPipe runs in one worker with a bounded Pico fallback and no identity or emotion analysis. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),video=document.getElementById("camera-preview"),geo=window.ICVisionGeometry;
 if(!stage||!video||!geo)return;
 const canvas=document.createElement("canvas");
 canvas.className="ic-soft-face-overlay";canvas.hidden=true;canvas.setAttribute("aria-hidden","true");
 video.insertAdjacentElement("afterend",canvas);
 const small=document.createElement("canvas"),blur=document.createElement("canvas"),mask=document.createElement("canvas"),maskSource=document.createElement("canvas");
 let out,low,soft,mat,maskCtx;
 try{out=canvas.getContext("2d");low=small.getContext("2d",{willReadFrequently:true});soft=blur.getContext("2d");mat=mask.getContext("2d");maskCtx=maskSource.getContext("2d")}catch{}
 const filterSupported=!!(out&&low&&soft&&mat&&maskCtx&&"filter" in soft&&"filter" in out);
 const capable=typeof Worker==="function"&&typeof OffscreenCanvas==="function"&&(!navigator.deviceMemory||navigator.deviceMemory>2)&&(!navigator.hardwareConcurrency||navigator.hardwareConcurrency>2)&&!navigator.connection?.saveData;
 let worker=null,ready=false,pending=false,latest=null,faceState="unknown",poseState="unknown",engine="unknown",faceModelStatus="loading",blurStatus="off",maskTime=0,
 analysisTime=0,seq=0,epoch=0,detectTimer=0,drawTimer=0,watchdog=0,allowEnhanced=capable,slow=0;
 let current="",workerMs=0,lastVideoTime=-1,lastDrawTime=-1,rawFace=null,lightState="unknown",motionState=null,shownFilter="",filterPixels=null;
 const faceTrack=geo.createFaceTrack(),maskTrack=geo.createMaskTrack(),guide=geo.createGuidance();
 const avatar=document.querySelector("[data-interviewer-avatar]"),compact=matchMedia("(max-width: 600px)");
 const cadence=()=>geo.visionCadence({avatar:avatar?.dataset.avatarMode==="3d",compact:compact.matches,workerMs});
 const running=()=>!document.hidden&&!video.hidden&&video.readyState>=2&&video.videoWidth>0&&stage.dataset.cameraReady==="true";
 const showTip=value=>{current=value;const tip=document.getElementById("ic-camera-tip");if(tip){if(tip.textContent!==value)tip.textContent=value;tip.hidden=!value}};
 function guidance(light,motion){
  if(!running()){guide.reset();showTip("");return ""}
  lightState=light;motionState=motion;
  let note="";
  if(light==="dim")note="Lighting is dim. Face a soft light.";
  else if(light==="bright")note="Too much glare. Move away from direct light.";
  else if(light==="backlit")note="Reduce bright light behind you, or face a soft light.";
  else if(faceState==="outside")note="Center your face in the camera.";
  else if(faceState==="small")note="Move a little closer to the camera.";
  else if(faceState==="close")note="Move back a little so your face fits comfortably.";
  else if(faceState==="missing")note="Position your face within the frame.";
  else if(faceState==="multiple")note="Keep only yourself in the interview frame.";
  else if(poseState==="shoulders")note="Try to keep both shoulders in view, if comfortable.";
  else if(poseState==="level")note="Try a level camera angle, if comfortable.";
  else if(motion==="movement")note="Keep the device steady.";
  else if(!document.getElementById("camera-filter-status")&&video.dataset.cameraFilter==="blur"&&(!filterSupported||blurStatus==="unavailable"||!allowEnhanced))note="Background blur unavailable. Your original preview is shown.";
  else if(!document.getElementById("camera-filter-status")&&video.dataset.cameraFilter==="blur"&&blurStatus==="loading")note="Preparing local background blur...";
  const next=guide.update(note,performance.now());if(next!==current)showTip(next);return current;
 }
 function clearOverlay(){if(!canvas.hidden){canvas.hidden=true;out?.clearRect(0,0,canvas.width,canvas.height)}shownFilter="";lastDrawTime=-1;}
 function clearVision(){
  pending=ready=false;latest=null;faceState=poseState=engine="unknown";analysisTime=maskTime=0;faceModelStatus="loading";blurStatus="off";workerMs=0;lastVideoTime=-1;rawFace=null;faceTrack.reset();maskTrack.reset();filterPixels=null;
  if(maskCtx)maskCtx.clearRect(0,0,maskSource.width,maskSource.height);
  low?.clearRect(0,0,small.width,small.height);soft?.clearRect(0,0,blur.width,blur.height);mat?.clearRect(0,0,mask.width,mask.height);
  clearOverlay();
 }
 function stopWorker(){epoch++;clearTimeout(detectTimer);clearTimeout(watchdog);worker?.terminate();worker=null;clearVision()}
 function reset(){
  stopWorker();clearTimeout(drawTimer);
  guide.reset();lightState="unknown";motionState=null;showTip("");window.ICCameraLook?.report();
 }
 function fallback(){
  stopWorker();
  if(!allowEnhanced)return;
  allowEnhanced=false;blurStatus="unavailable";
  if(running())setup();
 }
 function detect(){
  clearTimeout(detectTimer);if(!running())return;
  if(worker&&ready&&!pending&&low&&video.currentTime!==lastVideoTime){
   lastVideoTime=video.currentTime;
   const max=192,ratio=video.videoWidth/video.videoHeight;
   const w=ratio>=1?max:Math.max(48,Math.round(max*ratio)),h=ratio>=1?Math.max(48,Math.round(max/ratio)):max;
   if(small.width!==w||small.height!==h){small.width=w;small.height=h}
   try{
    low.drawImage(video,0,0,w,h);const bytes=low.getImageData(0,0,w,h).data;low.clearRect(0,0,w,h);
    pending=true;worker.postMessage({type:"frame",width:w,height:h,buffer:bytes.buffer,seq:++seq,allowEnhanced,pose:allowEnhanced,blur:allowEnhanced&&filterSupported&&video.dataset.cameraFilter==="blur"&&video.dataset.cameraIntensity!=="0"},[bytes.buffer]);
    clearTimeout(watchdog);watchdog=setTimeout(fallback,3500);
   }catch{fallback()}
  }
  detectTimer=setTimeout(detect,cadence().detectMs);
 }
 function acceptMask(m,stable){
  if(!m||!maskCtx||!(m.alpha instanceof Uint8Array)||!Number.isInteger(m.width)||!Number.isInteger(m.height)||m.width<1||m.height<1||m.width>256||m.height>256||m.alpha.length!==m.width*m.height)return false;
  const alpha=maskTrack.update(m.alpha,m.width,m.height,stable);
  if(!alpha)return false;
  if(maskSource.width!==m.width||maskSource.height!==m.height||!filterPixels){maskSource.width=m.width;maskSource.height=m.height;filterPixels=maskCtx.createImageData(m.width,m.height)}
  for(let i=0;i<alpha.length;i++)filterPixels.data[i*4+3]=alpha[i];
  maskCtx.putImageData(filterPixels,0,0);maskTime=performance.now();return true;
 }
 function setup(){
  if(!running()||worker)return;
  if(typeof Worker==="function"&&low){
   const owned=++epoch;
   try{
    worker=new Worker("/v2-static/face-detector/worker.js?v=mp-camera-polish-3");
    worker.onmessage=e=>{
     if(owned!==epoch||!running())return;
     const d=e.data;
     if(d.type==="ready"){clearTimeout(watchdog);ready=true;detect();return}
     if(d.type==="unavailable"){fallback();return}
     if(d.type!=="result"||d.seq!==seq||!pending)return;
     clearTimeout(watchdog);pending=false;analysisTime=performance.now();
     engine=d.engine==="mediapipe"?"mediapipe":"pico";faceModelStatus=["ready","unavailable","loading"].includes(d.faceModelStatus)?d.faceModelStatus:"loading";
     const next=d.count===1&&d.face&&[d.face.x,d.face.y,d.face.w,d.face.h].every(Number.isFinite)?d.face:null;
     const stable=geo.similarFace(rawFace,next);rawFace=next;latest=faceTrack.update(next);
     faceState=geo.frameIssue(next,d.count);
     poseState=["shoulders","level","centered"].includes(d.pose)&&d.count===1?d.pose:"unknown";
     blurStatus=typeof d.blurStatus==="string"?d.blurStatus:"unavailable";
     if(video.dataset.cameraFilter!=="blur"||d.count!==1||!acceptMask(d.mask,stable)){maskTime=0;maskTrack.reset()}
     guidance(lightState,motionState);
     if(Number.isFinite(d.ms)){
      workerMs=d.ms;slow=d.ms>500?slow+1:0;
      if(slow>=3&&allowEnhanced){fallback();return}
     }
    };
    worker.onerror=fallback;
    watchdog=setTimeout(fallback,3500);
   }catch{worker=null;allowEnhanced=false;blurStatus="unavailable"}
  }
  draw();
 }
 function region(x,y,rx,ry,alpha){
  mat.save();mat.translate(x,y);mat.scale(rx,ry);
  const gradient=mat.createRadialGradient(0,0,.12,0,0,1);
  gradient.addColorStop(0,"rgba(255,255,255,"+alpha+")");
  gradient.addColorStop(.72,"rgba(255,255,255,"+alpha*.75+")");
  gradient.addColorStop(1,"rgba(255,255,255,0)");
  mat.fillStyle=gradient;mat.fillRect(-1,-1,2,2);mat.restore();
 }
 function draw(){
  clearTimeout(drawTimer);if(!running()){clearOverlay();return}
  const f=latest,filter=video.dataset.cameraFilter,now=performance.now();
  const skin=filter==="soft"&&f&&engine==="mediapipe"&&faceState==="centered"&&now-analysisTime<1800;
  const background=filter==="blur"&&blurStatus==="ready"&&maskTime>0&&now-maskTime<1800&&faceState!=="multiple";
  if(!["soft","blur"].includes(filter)){clearOverlay();window.ICCameraLook?.report();return}
  if(video.dataset.cameraIntensity==="0"){clearOverlay();window.ICCameraLook?.report(filter==="soft"?"Natural lighting only. Smoothing off.":"Background blur off. Original preview shown.");return}
  if(!filterSupported||(!skin&&!background)){
   clearOverlay();
   const message=filter==="blur"?(!filterSupported||!allowEnhanced||blurStatus==="unavailable"?"Blur unavailable. Original preview shown.":blurStatus==="no-person"?"Keep one person in frame for background blur.":"Preparing background blur..."):(!filterSupported||!allowEnhanced||faceModelStatus==="unavailable"?"Natural lighting only. Smoothing unavailable.":engine==="mediapipe"?"Center your face for soft skin preview.":"Preparing soft skin preview...");
   window.ICCameraLook?.report(message);drawTimer=setTimeout(draw,100);return;
  }
  if(video.currentTime===lastDrawTime&&shownFilter===filter){drawTimer=setTimeout(draw,cadence().drawMs);return}
  lastDrawTime=video.currentTime;
  try{
   const ratio=Math.min(1,cadence().maxEdge/Math.max(video.videoWidth,video.videoHeight));
   const w=Math.round(video.videoWidth*ratio),h=Math.round(video.videoHeight*ratio);
   const params=window.ICCameraLook?.parameters((f?.w||0)*w,Math.max(w,h))||{skinOpacity:.36,skinRadius:1.3,blurRadius:9};
   if(canvas.width!==w||canvas.height!==h){canvas.width=blur.width=mask.width=w;canvas.height=blur.height=mask.height=h}
   mat.clearRect(0,0,w,h);soft.clearRect(0,0,w,h);out.clearRect(0,0,w,h);
   soft.globalCompositeOperation="source-over";
   if(background){
    // Blur the background, then composite the original person with a feathered mask.
    // Keep the blurred background aligned with the foreground; no stretched halo.
    out.drawImage(video,0,0,w,h);out.filter="blur("+params.blurRadius.toFixed(1)+"px)";out.drawImage(video,0,0,w,h);out.filter="none";
    mat.filter="blur(1.25px)";mat.drawImage(maskSource,0,0,w,h);mat.filter="none";
    soft.drawImage(video,0,0,w,h);soft.globalCompositeOperation="destination-in";soft.drawImage(mask,0,0);soft.globalCompositeOperation="source-over";
    out.drawImage(blur,0,0);
   }else{
    const cx=f.x*w,cy=f.y*h,fw=f.w*w,fh=f.h*h;
    region(cx-fw*.22,cy+fh*.14,fw*.145,fh*.135,params.skinOpacity);region(cx+fw*.22,cy+fh*.14,fw*.145,fh*.135,params.skinOpacity);region(cx,cy-fh*.26,fw*.23,fh*.10,params.skinOpacity*.72);
    soft.filter="blur("+params.skinRadius.toFixed(2)+"px)";soft.drawImage(video,0,0,w,h);soft.filter="none";
    soft.globalCompositeOperation="destination-in";soft.drawImage(mask,0,0);soft.globalCompositeOperation="source-over";out.drawImage(blur,0,0);
   }
   canvas.dataset.cameraFilter=filter;canvas.hidden=false;shownFilter=filter;window.ICCameraLook?.report(filter==="soft"?"Soft skin active.":"Background blur active.");
  }catch{clearOverlay()}
  drawTimer=setTimeout(draw,cadence().drawMs);
 }
 window.ICFaceCamera={guidance,reset,supportsSmoothing:()=>filterSupported,faceState:()=>faceState,poseState:()=>poseState,engine:()=>engine};
 window.addEventListener("ic:camera-state",()=>{if(running())setup();else reset()});
 window.addEventListener("ic:camera-look",()=>{clearOverlay();maskTime=0;maskTrack.reset();if(running())draw()});
 window.addEventListener("ic:camera-intensity",()=>{lastDrawTime=-1;if(video.dataset.cameraIntensity==="0")clearOverlay();clearTimeout(drawTimer);if(running())drawTimer=setTimeout(draw,0)});
 document.addEventListener("visibilitychange",()=>{if(document.hidden)reset();else if(running())setup()});
 window.addEventListener("pagehide",reset,{once:true});
 if(running())setup();
})();
