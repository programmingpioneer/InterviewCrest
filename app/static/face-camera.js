/* Private camera self-view enhancement and location-based framing help.
   Raw camera remains the source for device checks; nothing leaves this page. */
(() => {
 "use strict";
 const stage=document.querySelector(".call-stage"),video=document.getElementById("camera-preview");
 if(!stage||!video)return;
 const canvas=document.createElement("canvas");
 canvas.className="ic-soft-face-overlay";canvas.hidden=true;canvas.setAttribute("aria-hidden","true");
 video.insertAdjacentElement("afterend",canvas);
 const small=document.createElement("canvas"),blur=document.createElement("canvas"),mask=document.createElement("canvas");
 let out,low,soft,mat;
 try{out=canvas.getContext("2d");low=small.getContext("2d",{willReadFrequently:true});soft=blur.getContext("2d");mat=mask.getContext("2d")}catch{}
 const filterSupported=!!(out&&low&&soft&&mat&&"filter" in soft);
 let worker=null,ready=false,pending=false,latest=null,faceState="unknown",analysisTime=0,seq=0,epoch=0,detectTimer=0,drawTimer=0,watchdog=0;
 let issue=null,issueCount=0,clearCount=0,current="";
 const running=()=>!document.hidden&&!video.hidden&&video.readyState>=2&&video.videoWidth>0&&stage.dataset.cameraReady==="true";
 const showTip=value=>{current=value;const tip=document.getElementById("ic-camera-tip");if(tip){if(tip.textContent!==value)tip.textContent=value;tip.hidden=!value}};
 function stabilized(next){
  if(!next){issue=null;issueCount=0;if(++clearCount>=2)showTip("");return current}
  clearCount=0;if(next===issue)issueCount++;else{issue=next;issueCount=1}
  if(issueCount>=2)showTip(next);return current;
 }
 function guidance(light,motion){
  if(!running()){showTip("");return ""}
  let note="";
  if(light==="dim")note="Lighting is dim. Face a soft light.";
  else if(light==="bright")note="Too much glare. Move away from direct light.";
  else if(faceState==="outside")note="Center your face in the camera.";
  else if(faceState==="small")note="Move a little closer to the camera.";
  else if(faceState==="missing")note="Position your face within the frame.";
  else if(motion==="movement")note="Keep the device steady.";
  return stabilized(note);
 }
 function clearOverlay(){canvas.hidden=true;if(out)out.clearRect(0,0,canvas.width,canvas.height)}
 function reset(){
  epoch++;clearTimeout(detectTimer);clearTimeout(drawTimer);clearTimeout(watchdog);
  worker?.terminate();worker=null;ready=pending=false;latest=null;faceState="unknown";analysisTime=0;
  issue=null;issueCount=clearCount=0;showTip("");clearOverlay();
 }
 function detect(){
  clearTimeout(detectTimer);if(!running())return;
  if(worker&&ready&&!pending&&low){
   const max=192,ratio=video.videoWidth/video.videoHeight;
   const w=ratio>=1?max:Math.max(48,Math.round(max*ratio)),h=ratio>=1?Math.max(48,Math.round(max/ratio)):max;
   if(small.width!==w||small.height!==h){small.width=w;small.height=h}
   try{
    low.drawImage(video,0,0,w,h);const bytes=low.getImageData(0,0,w,h).data;
    pending=true;worker.postMessage({type:"frame",width:w,height:h,buffer:bytes.buffer,seq:++seq},[bytes.buffer]);
    clearTimeout(watchdog);watchdog=setTimeout(()=>{pending=false;latest=null;faceState="unknown";clearOverlay()},1400);
   }catch{pending=false;latest=null;faceState="unknown";clearOverlay()}
  }
  detectTimer=setTimeout(detect,350);
 }
 function setup(){
  if(!running()||worker)return;
  if(typeof Worker==="function"&&low){
   const owned=++epoch;
   try{
    worker=new Worker("/v2-static/face-detector/worker.js");
    worker.onmessage=e=>{
     if(owned!==epoch||!running())return;
     if(e.data.type==="ready"){ready=true;detect();return}
     if(e.data.type==="unavailable"){ready=false;pending=false;latest=null;faceState="unknown";clearOverlay();return}
     if(e.data.type!=="result"||e.data.seq!==seq)return;
     clearTimeout(watchdog);pending=false;analysisTime=performance.now();
     const f=e.data.face;
     // Avoid highlighting a bystander or an unreliable/multiple candidate.
     if(e.data.count>1){latest=null;faceState="unknown";return}
     latest=f&&[f.x,f.y,f.w,f.h].every(Number.isFinite)?f:null;
     if(!latest)faceState="missing";
     else if(f.x<.21||f.x>.79||f.y<.20||f.y>.78)faceState="outside";
     else if(f.h<.22)faceState="small";
     else faceState="centered";
    };
    worker.onerror=()=>{ready=false;pending=false;latest=null;faceState="unknown";clearOverlay()};
   }catch{worker=null}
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
  const f=latest;
  if(video.dataset.cameraFilter!=="soft"||!filterSupported||!f||faceState!=="centered"||performance.now()-analysisTime>1400){
   clearOverlay();drawTimer=setTimeout(draw,100);return;
  }
  try{
   const ratio=Math.min(1,480/Math.max(video.videoWidth,video.videoHeight));
   const w=Math.round(video.videoWidth*ratio),h=Math.round(video.videoHeight*ratio);
   if(canvas.width!==w||canvas.height!==h){canvas.width=blur.width=mask.width=w;canvas.height=blur.height=mask.height=h}
   const cx=f.x*w,cy=f.y*h,fw=f.w*w,fh=f.h*h;
   // Feathered cheek and forehead regions; do not blur eye or mouth center.
   mat.clearRect(0,0,w,h);region(cx-fw*.19,cy+fh*.13,fw*.17,fh*.16,.46);region(cx+fw*.19,cy+fh*.13,fw*.17,fh*.16,.46);
   region(cx,cy-fh*.23,fw*.25,fh*.11,.35);
   soft.clearRect(0,0,w,h);soft.globalCompositeOperation="source-over";soft.filter="blur("+Math.max(1.2,fw*.015).toFixed(2)+"px)";
   soft.drawImage(video,0,0,w,h);soft.filter="none";soft.globalCompositeOperation="destination-in";soft.drawImage(mask,0,0);soft.globalCompositeOperation="source-over";
   out.clearRect(0,0,w,h);out.drawImage(blur,0,0);canvas.hidden=false;
   canvas.dataset.cameraFilter="soft";
  }catch{clearOverlay()}
  drawTimer=setTimeout(draw,66); // 15fps overlay, raw preview remains native frame rate.
 }
 window.ICFaceCamera={guidance,reset,supportsSmoothing:()=>filterSupported,faceState:()=>faceState};
 window.addEventListener("ic:camera-state",()=>{if(running())setup();else reset()});
 document.addEventListener("visibilitychange",()=>{if(document.hidden)reset();else if(running())setup()});
 window.addEventListener("pagehide",reset,{once:true});
 if(running())setup();
})();
