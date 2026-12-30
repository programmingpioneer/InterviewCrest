/* Local camera geometry and optional person mask. Never export face landmarks,
   identities, expression coefficients, raw frames, or model confidence. */
importScripts("/v2-static/face-detector/pico.js","/v2-static/face-detector/vision-geometry.js?v=mp-camera-polish-3");
const {faceBounds,personConfidenceMask,poseGuidance}=ICVisionGeometry;
const ROOT="/v2-static/mediapipe-0.10.32/";
let classifier=null,visionPromise=null,faceModel=null,segmenter=null,faceLoading=false,segmentLoading=false,
 faceFailed=false,segmentFailed=false,poseModel=null,poseLoading=false,poseFailed=false,lastPose=0,poseState='unknown',canvas=null,context=null,lastStamp=0;
fetch("/v2-static/face-detector/facefinder.bin",{cache:"force-cache"}).then(r=>{if(!r.ok)throw Error();return r.arrayBuffer()}).then(b=>{
 if(b.byteLength!==239632)throw Error();
 classifier=pico.unpack_cascade(new Int8Array(b));
 postMessage({type:"ready"});
}).catch(()=>postMessage({type:"unavailable"}));
function vision(){
 if(!visionPromise)visionPromise=(async()=>{
  if(typeof OffscreenCanvas!=="function")throw Error("unsupported");
  const sdk=await import(ROOT+"vision_bundle.mjs");
  const files=await sdk.FilesetResolver.forVisionTasks(ROOT+"wasm");
  return {sdk,files};
 })();
 return visionPromise;
}
function loadFace(){
 if(faceLoading||faceModel||faceFailed)return;
 faceLoading=true;
 vision().then(({sdk,files})=>sdk.FaceLandmarker.createFromOptions(files,{
  baseOptions:{modelAssetPath:ROOT+"face_landmarker.task",delegate:"CPU"},runningMode:"VIDEO",numFaces:2,
  minFaceDetectionConfidence:.55,minFacePresenceConfidence:.55,minTrackingConfidence:.55,
  outputFaceBlendshapes:false,outputFacialTransformationMatrixes:false
 })).then(model=>{faceModel=model}).catch(()=>{faceFailed=true}).finally(()=>{faceLoading=false});
}
function loadSegmenter(){
 if(segmentLoading||segmenter||segmentFailed)return;
 segmentLoading=true;
 vision().then(({sdk,files})=>sdk.ImageSegmenter.createFromOptions(files,{
  baseOptions:{modelAssetPath:ROOT+"selfie_segmenter.tflite",delegate:"CPU"},runningMode:"VIDEO",
  outputCategoryMask:false,outputConfidenceMasks:true
 })).then(model=>{segmenter=model}).catch(()=>{segmentFailed=true}).finally(()=>{segmentLoading=false});
}
function loadPose(){
 if(poseLoading||poseModel||poseFailed||!faceModel)return;
 poseLoading=true;
 vision().then(({sdk,files})=>sdk.PoseLandmarker.createFromOptions(files,{
  baseOptions:{modelAssetPath:ROOT+"pose_landmarker_lite.task",delegate:"CPU"},runningMode:"VIDEO",numPoses:1,
  minPoseDetectionConfidence:.6,minPosePresenceConfidence:.6,minTrackingConfidence:.6,outputSegmentationMasks:false
 })).then(model=>{poseModel=model}).catch(()=>{poseFailed=true}).finally(()=>{poseLoading=false});
}
function picoFace(rgba,w,h){
 const gray=new Uint8Array(w*h);
 for(let i=0,j=0;i<gray.length;i++,j+=4)gray[i]=.2*rgba[j]+.7*rgba[j+1]+.1*rgba[j+2];
 const min=Math.max(20,Math.round(Math.min(w,h)*.19));
 let dets=pico.run_cascade({pixels:gray,nrows:h,ncols:w,ldim:w},classifier,{shiftfactor:.1,minsize:min,maxsize:Math.min(w,h),scalefactor:1.15});
 dets=pico.cluster_detections(dets,.2).filter(d=>d[3]>=18).sort((a,b)=>b[3]-a[3]);
 const d=dets[0];
 return {face:d?{x:d[1]/w,y:d[0]/h,w:d[2]/w,h:d[2]/h}:null,count:dets.length};
}
onmessage=e=>{
 if(!classifier||e.data.type!=="frame")return;
 const {width:w,height:h,buffer,seq,allowEnhanced,blur,pose}=e.data;
 if(!Number.isInteger(w)||!Number.isInteger(h)||w<20||h<20||w>256||h>256||!(buffer instanceof ArrayBuffer)||buffer.byteLength!==w*h*4||!Number.isInteger(seq))return;
 try{
  const started=performance.now(),rgba=new Uint8ClampedArray(buffer);
  let engine="pico",found=null,mask=null,blurStatus=blur?"unavailable":"off";
  if(allowEnhanced===true&&typeof OffscreenCanvas==="function"){
   loadFace();if(blur===true)loadSegmenter();if(pose===true)loadPose();
   if(blur)blurStatus=segmentFailed?"unavailable":"loading";
   if(faceModel||(blur&&segmenter)){
    if(!canvas){canvas=new OffscreenCanvas(w,h);context=canvas.getContext("2d")}
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
    context.putImageData(new ImageData(rgba,w,h),0,0);
    const stamp=Math.max(lastStamp+1,performance.now());lastStamp=stamp;
    if(faceModel){
     try{
      const result=faceModel.detectForVideo(canvas,stamp),faces=result.faceLandmarks||[];
      found={face:faces.length===1?faceBounds(faces[0]):null,count:faces.length};engine="mediapipe";
     }catch{try{faceModel.close()}catch{}faceModel=null;faceFailed=true}
    }
    if(pose===true&&poseModel&&found?.count===1&&stamp-lastPose>=1400){
     lastPose=stamp;
     try{const result=poseModel.detectForVideo(canvas,stamp),poses=result.landmarks||[];poseState=poseGuidance(poses[0],poses.length)}
     catch{try{poseModel.close()}catch{}poseModel=null;poseFailed=true;poseState="unknown"}
    }
    if(!found||found.count!==1||stamp-lastPose>3000)poseState="unknown";
    if(blur===true&&segmenter){
     try{
      segmenter.segmentForVideo(canvas,stamp,result=>{
       // This pinned binary selfie model outputs a single foreground probability mask.
       // Its category mask encodes 0=person and 255=background, not portable labels.
       const masks=result.confidenceMasks;if(!masks||masks.length!==1)return;
       const m=masks[0],alpha=personConfidenceMask(m.getAsFloat32Array(),m.width,m.height);
       if(alpha)mask={width:m.width,height:m.height,alpha};
      });
      blurStatus=mask?"ready":"no-person";
     }catch{try{segmenter.close()}catch{}segmenter=null;segmentFailed=true;blurStatus="unavailable"}
    }
    context.clearRect(0,0,w,h);
   }
  }
  if(!found)found=picoFace(rgba,w,h);
  // Multiple people are not highlighted, identified, or analyzed separately.
  if(found.count!==1)found.face=null;
  const faceModelStatus=!allowEnhanced||faceFailed?"unavailable":faceModel?"ready":"loading";
  const message={type:"result",seq,face:found.face,count:found.count,engine,faceModelStatus,blurStatus,pose:poseState,ms:performance.now()-started};
  if(mask&&found.count===1){message.mask=mask;postMessage(message,[mask.alpha.buffer])}
  else {if(blurStatus==="ready")message.blurStatus="no-person";postMessage(message)}
 }catch{postMessage({type:"unavailable"})}
};
