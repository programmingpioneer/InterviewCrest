/* Local camera math. Only normalized framing geometry leaves the vision worker. */
(function(root){
 "use strict";
 const finite=Number.isFinite;
 function faceBounds(points){
  if(!Array.isArray(points)||points.length<3||points.length>478)return null;
  let left=1,right=0,top=1,bottom=0;
  for(const p of points){
   if(!p||!finite(p.x)||!finite(p.y)||p.x<-.15||p.x>1.15||p.y<-.15||p.y>1.15)return null;
   left=Math.min(left,Math.max(0,p.x));right=Math.max(right,Math.min(1,p.x));
   top=Math.min(top,Math.max(0,p.y));bottom=Math.max(bottom,Math.min(1,p.y));
  }
  if(right-left<.03||bottom-top<.03)return null;
  return {x:(left+right)/2,y:(top+bottom)/2,w:right-left,h:bottom-top};
 }
 function frameIssue(f,count){
  if(count>1)return "multiple";
  if(count===0)return "missing";
  if(!f||![f.x,f.y,f.w,f.h].every(finite))return "unknown";
  if(f.x<.21||f.x>.79||f.y<.20||f.y>.78)return "outside";
  if(f.h<.22)return "small";
  if(f.h>.80||f.w>.85)return "close";
  return "centered";
 }
 function frameWatchdog(limit=5000){
  let previous=null,last=0;
  return {reset(){previous=null;last=0},observe(frame,now){
   if(!finite(frame)||!finite(now)){this.reset();return false}
   if(previous!==frame||now<last){previous=frame;last=now;return false}
   return now-last>=limit;
  }};
 }
 function normalizeCameraChoice(value){
  return ["default","front","rear"].includes(value)||typeof value==="string"&&value.startsWith("device:")&&value.length>7&&value.length<=519&&!/[\x00-\x1f]/.test(value)?value:"default";
 }
 function sessionCameraChoice(record,id){return record&&record.id===id?normalizeCameraChoice(record.choice):"default"}
 function cameraConstraints(low,value="default"){
  const choice=normalizeCameraChoice(value),quality={width:{ideal:low?640:1280},height:{ideal:low?480:720},frameRate:{ideal:low?20:24,max:30}};
  if(choice.startsWith("device:"))return {...quality,deviceId:{exact:choice.slice(7)}};
  return {...quality,facingMode:choice==="default"?{ideal:"user"}:{exact:choice==="front"?"user":"environment"}};
 }
 function createQualityMonitor(low=false){
  let downgraded=!!low,slow=0;
  return {observe(frames,elapsed){
   if(downgraded||!finite(frames)||!finite(elapsed)||elapsed<1000||elapsed>5000||frames<=0){slow=0;return false}
   slow=frames*1000/elapsed<13?slow+1:0;
   if(slow>=3){downgraded=true;return true}return false;
  },reset(){slow=0},get downgraded(){return downgraded}};
 }
 function personConfidenceMask(mask,w,h){
  if(!(mask instanceof Float32Array)||!Number.isInteger(w)||!Number.isInteger(h)||w<1||h<1||w>256||h>256||mask.length!==w*h)return null;
  const out=new Uint8Array(mask.length);let count=0;
  for(let i=0;i<mask.length;i++){
   const v=mask[i];if(!finite(v)||v<0||v>1)return null;
   out[i]=Math.round(255*Math.max(0,Math.min(1,(v-.25)/.5)));if(v>=.5)count++;
  }
  return count>mask.length*.02&&count<mask.length*.98?out:null;
 }
 function poseGuidance(points,count){
  if(count!==1||!Array.isArray(points)||points.length!==33)return "unknown";
  const a=points[11],b=points[12];
  if(!a||!b||![a.x,a.y,b.x,b.y,a.visibility,b.visibility].every(finite)||Math.min(a.visibility,b.visibility)<.65)return "unknown";
  if([a.x,a.y,b.x,b.y].some(v=>v<.04||v>.96))return "shoulders";
  const span=Math.abs(a.x-b.x);if(span<.15)return "unknown";
  if(Math.abs(a.y-b.y)>span*.32)return "level";
  return "centered";
 }
 function visionCadence({avatar=false,compact=false,workerMs=0}={}){
  const shared=avatar&&compact,slow=finite(workerMs)&&workerMs>220;
  return {detectMs:slow?(shared?900:700):(shared?550:350),drawMs:shared?100:66,maxEdge:shared?384:480};
 }
 function similarFace(a,b){
  return !!(a&&b&&[a.x,a.y,a.w,a.h,b.x,b.y,b.w,b.h].every(finite)&&Math.abs(a.x-b.x)<.055&&Math.abs(a.y-b.y)<.055&&Math.abs(a.w-b.w)<.08&&Math.abs(a.h-b.h)<.08);
 }
 function createFaceTrack(){
  let old=null;
  return {update(next){
   if(!next||![next.x,next.y,next.w,next.h].every(finite)){old=null;return null}
   const stable=similarFace(old,next);
   old=stable?Object.fromEntries(["x","y","w","h"].map(k=>[k,old[k]+(next[k]-old[k])*.62])):{...next};
   return {...old};
  },reset(){old=null}};
 }
 function createMaskTrack(){
  let previous=null,width=0,height=0;
  return {update(alpha,w,h,stable){
   if(!(alpha instanceof Uint8Array)||w<1||h<1||w>256||h>256||alpha.length!==w*h){this.reset();return null}
   const out=new Uint8Array(alpha);
   if(stable&&previous&&w===width&&h===height){
    let delta=0;for(let i=0;i<alpha.length;i++)delta+=Math.abs(alpha[i]-previous[i]);
    // Significant shape changes are immediate; only small boundary uncertainty is smoothed.
    if(delta/alpha.length<23)for(let i=0;i<alpha.length;i++)if(alpha[i]>0&&alpha[i]<255&&previous[i]>0&&previous[i]<255)out[i]=Math.round(.74*alpha[i]+.26*previous[i]);
   }
   previous=out.slice();width=w;height=h;return out;
  },reset(){previous=null;width=height=0}};
 }
 function createGuidance(){
  let candidate="",since=0,current="";
  return {update(next,now){
   if(!finite(now))return current;
   if(next!==candidate||now<since){candidate=next;since=now}
   if(now-since>=(candidate?900:400))current=candidate;
   return current;
  },reset(){candidate=current="";since=0}};
 }
 const api={faceBounds,frameIssue,frameWatchdog,cameraConstraints,normalizeCameraChoice,sessionCameraChoice,createQualityMonitor,poseGuidance,personConfidenceMask,visionCadence,similarFace,createFaceTrack,createMaskTrack,createGuidance};
 if(typeof module!=="undefined"&&module.exports)module.exports=api;
 else root.ICVisionGeometry=api;
})(typeof self!=="undefined"?self:globalThis);
