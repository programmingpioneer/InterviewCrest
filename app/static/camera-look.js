/* Local-only cosmetic preview and coarse, non-biometric scene guidance. */
(() => {
 "use strict";
 const FILTERS=new Set(["original","natural","soft","warm"]);
 const normalizeFilter=value=>FILTERS.has(value)?value:"original";
 const sessionFilter=(record,id)=>record&&typeof id==="string"&&record.id===id?normalizeFilter(record.filter):"original";
 function sceneMonitor(){
  let previous=null,values=[],last=null;
  function reset(){previous=null;values=[];last=null}
  function observe(pixels,now){
   if(!pixels||!pixels.length||pixels.length%4!==0||!Number.isFinite(now)){reset();return null}
   const frame=new Float32Array(pixels.length/4);
   let mean=0;
   for(let i=0;i<frame.length;i++){let j=i*4;frame[i]=.2126*pixels[j]+.7152*pixels[j+1]+.0722*pixels[j+2];mean+=frame[i]}
   mean/=frame.length;
   if(previous&&previous.frame.length===frame.length&&now>=previous.at&&now-previous.at<=4000){
    let difference=0,shift=mean-previous.mean;
    for(let i=0;i<frame.length;i++)difference+=Math.abs(frame[i]-previous.frame[i]-shift);
    values.push(difference/frame.length>=13);if(values.length>3)values.shift();
   }else values=[];
   previous={frame,mean,at:now};last=now;
   return latest(now)
  }
  function latest(now){return last!==null&&now>=last&&now-last<=4000&&values.length===3?(values.filter(Boolean).length>=2?"movement":"steady"):null}
  return {observe,latest,reset};
 }
 if(typeof module!=="undefined"&&module.exports){module.exports={normalizeFilter,sessionFilter,sceneMonitor};return}
 const stage=document.querySelector(".call-stage"),video=document.getElementById("camera-preview");
 if(!stage||!video)return;
 const session=stage.dataset.guest,choices=[...document.querySelectorAll("[data-camera-look]")],monitor=sceneMonitor();
 let selected="original";
 const read=key=>{try{return JSON.parse(sessionStorage.getItem(key)||"null")}catch{return null}};
 const write=(key,value)=>{try{sessionStorage.setItem(key,JSON.stringify(value))}catch{}};
 function apply(value){selected=normalizeFilter(value);video.dataset.cameraFilter=selected;
  for(const choice of choices)choice.setAttribute("aria-pressed",String(choice.dataset.cameraLook===selected));
 }
 apply(session?sessionFilter(read("ic:camera-look-session"),session):normalizeFilter(read("ic:camera-look-draft")));
 for(const choice of choices)choice.addEventListener("click",()=>{apply(choice.dataset.cameraLook);write("ic:camera-look-draft",selected)});
 window.ICCameraLook={persistForSession(id){if(!session&&typeof id==="string"&&id.length<=128)write("ic:camera-look-session",{id,filter:selected})},
  observe(pixels){return monitor.observe(pixels,performance.now())},
  latestMotion(){return monitor.latest(performance.now())},
  reset(){monitor.reset()}};
 window.addEventListener("pagehide",()=>monitor.reset(),{once:true});
})();