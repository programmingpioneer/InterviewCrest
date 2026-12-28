/* Face location only, entirely on-device. No identity, emotion or gaze analysis. */
importScripts("/v2-static/face-detector/pico.js");
let classifier=null;
fetch("/v2-static/face-detector/facefinder.bin",{cache:"force-cache"}).then(r=>{if(!r.ok)throw Error();return r.arrayBuffer()}).then(b=>{
 if(b.byteLength!==239632)throw Error();
 classifier=pico.unpack_cascade(new Int8Array(b));
 postMessage({type:"ready"});
}).catch(()=>postMessage({type:"unavailable"}));
onmessage=e=>{
 if(!classifier||e.data.type!=="frame")return;
 const {width:w,height:h,buffer,seq}=e.data;
 if(!Number.isInteger(w)||!Number.isInteger(h)||w<20||h<20||w>256||h>256||!(buffer instanceof ArrayBuffer)||buffer.byteLength!==w*h*4)return;
 try{
  const t=performance.now(),rgba=new Uint8ClampedArray(buffer),gray=new Uint8Array(w*h);
  for(let i=0,j=0;i<gray.length;i++,j+=4)gray[i]=.2*rgba[j]+.7*rgba[j+1]+.1*rgba[j+2];
  const min=Math.max(20,Math.round(Math.min(w,h)*.19));
  let dets=pico.run_cascade({pixels:gray,nrows:h,ncols:w,ldim:w},classifier,{shiftfactor:.1,minsize:min,maxsize:Math.min(w,h),scalefactor:1.15});
  dets=pico.cluster_detections(dets,.2).filter(d=>d[3]>=18).sort((a,b)=>b[3]-a[3]);
  const d=dets[0];
  // Return normalized location only; never save the image or face features.
  const face=d?{x:d[1]/w,y:d[0]/h,w:d[2]/w,h:d[2]/h}:null;
  postMessage({type:"result",seq,face,count:dets.length,ms:performance.now()-t});
 }catch{postMessage({type:"unavailable"})}
};
