(() => {
 "use strict";
 function brightness(pixels){
  if(!pixels||!pixels.length||pixels.length%4!==0)return null;
  let sum=0;
  for(let i=0;i<pixels.length;i+=4)sum+=.2126*pixels[i]+.7152*pixels[i+1]+.0722*pixels[i+2];
  const mean=sum/(pixels.length/4);
  return mean<55?"dim":mean>215?"bright":"moderate";
 }
 if(typeof module!=="undefined"&&module.exports){module.exports=brightness;return;}
 const video=document.querySelector("#camera-preview"),panel=document.querySelector("#camera-coaching");
 const light=document.querySelector("#camera-light"),frame=document.querySelector("#camera-frame");
 const guide=document.querySelector(".camera-guide"),guideToggle=document.querySelector("#camera-guide-toggle");
 const toggle=document.querySelector("#camera-check");
 const canvas=document.createElement("canvas");canvas.width=48;canvas.height=32;
 let ctx=null;try{ctx=canvas.getContext("2d",{willReadFrequently:true});}catch{}
 let timer=0,deadline=0;
 const messages={dim:"Scene appears dim. Try a soft light in front of you.",bright:"Scene appears bright. Reduce glare or direct light.",moderate:"Scene brightness is moderate. Check your own preview."};
 function say(message){if(light.textContent!==message)light.textContent=message;}
 function stop(message="Not checked"){
  clearInterval(timer);clearTimeout(deadline);timer=deadline=0;
  ctx?.clearRect(0,0,48,32);say(message);
  toggle.textContent="Check lighting";toggle.setAttribute("aria-pressed","false");
 }
 function sample(){
  if(video.hidden||!video.srcObject||document.hidden){stop();return;}
  if(!ctx||video.readyState<2||!video.videoWidth){say("Waiting for camera preview.");return;}
  try{
   ctx.drawImage(video,0,0,48,32);
   const pixels=ctx.getImageData(0,0,48,32).data;
   say(messages[brightness(pixels)]||"Lighting check unavailable.");
  }catch{stop("Lighting check unavailable.");}
  finally{ctx.clearRect(0,0,48,32);}
 }
 function sync(){
  panel.hidden=frame.hidden=video.hidden;
  if(video.hidden){stop();guide.hidden=false;guideToggle.setAttribute("aria-pressed","true");guideToggle.textContent="Hide framing guide";}
 }
 guideToggle.addEventListener("click",()=>{
  guide.hidden=!guide.hidden;guideToggle.setAttribute("aria-pressed",String(!guide.hidden));
  guideToggle.textContent=guide.hidden?"Show framing guide":"Hide framing guide";
 });
 toggle.addEventListener("click",()=>{
  if(timer){stop("Lighting check stopped.");return;}
  if(video.hidden||document.hidden||!ctx)return;
  toggle.textContent="Stop lighting check";toggle.setAttribute("aria-pressed","true");
  timer=setInterval(sample,1000);deadline=setTimeout(()=>stop("Lighting check ended. Run another check if needed."),30000);sample();
 });
 if(!ctx){toggle.disabled=true;}
 new MutationObserver(sync).observe(video,{attributes:true,attributeFilter:["hidden"]});
 document.addEventListener("visibilitychange",()=>{if(document.hidden)stop();});
 window.addEventListener("pagehide",()=>stop());
 sync();
})();
