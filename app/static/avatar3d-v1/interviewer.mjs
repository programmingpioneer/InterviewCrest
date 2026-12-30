/* Human-like 3D interview companion. Native Rocketbox rig, local HeadAudio
   visemes, and a single existing interviewer audio path. No microphone input. */
import * as THREE from "./three/three.module.min.js";
import { GLTFLoader } from "./three/addons/loaders/GLTFLoader.js";
import {createSpeechMotion,createSpeechRig,createFaceMotion,createFrameBudget,conversationPhase,createAttentionMotion,renderInterval,createRenderClock} from "./speech-motion.mjs?v=fluid-1";
import {refineHeadMaterial} from "./studio-skin.mjs?v=1";
import {addFemaleHijab} from "./female-hijab.mjs?v=ensemble-1";
const names=["viseme_aa","viseme_E","viseme_I","viseme_O","viseme_U","viseme_PP","viseme_SS","viseme_TH","viseme_DD","viseme_FF","viseme_kk","viseme_nn","viseme_RR","viseme_CH","viseme_sil"];
const worklets=new WeakMap();
const asset=name=>new URL(name,import.meta.url).href;
function prepare(context){
 if(!context?.audioWorklet||typeof AudioWorkletNode!=="function")return Promise.reject(Error("worklet unavailable"));
 if(!worklets.has(context))worklets.set(context,Promise.all([context.audioWorklet.addModule(asset("headworklet.min.mjs")),import("./headaudio.min.mjs")]).then(([,m])=>m.HeadAudio));
 return worklets.get(context);
}
function studioBackground(){
 const canvas=document.createElement("canvas");canvas.width=256;canvas.height=256;
 const ctx=canvas.getContext("2d");if(!ctx)return new THREE.Color(0x233b51);
 const g=ctx.createRadialGradient(132,85,14,132,110,215);
 g.addColorStop(0,"#687986");g.addColorStop(.55,"#394b5b");g.addColorStop(1,"#182633");
 ctx.fillStyle=g;ctx.fillRect(0,0,256,256);
 // Muted defocused studio panels, without expensive scene geometry or image downloads.
 ctx.fillStyle="rgba(218,231,241,.035)";ctx.fillRect(8,0,40,256);ctx.fillRect(207,0,22,256);
 const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;return texture;
}
function disposeScene(obj){
 const geometries=new Set(),materials=new Set(),textures=new Set();
 obj?.traverse(node=>{
  if(node.geometry)geometries.add(node.geometry);
  for(const material of (Array.isArray(node.material)?node.material:[node.material])){
   if(!material)continue;materials.add(material);
   for(const v of Object.values(material))if(v?.isTexture)textures.add(v);
  }
 });
 for(const t of textures){try{t.source?.data?.close?.()}catch{}t.dispose()}
 for(const g of geometries)g.dispose();for(const m of materials)m.dispose();
}
function relaxArms(obj){
 for(const side of ["L","R"]){
  const arm=obj.getObjectByName("Bip01_"+side+"_UpperArm"),elbow=obj.getObjectByName("Bip01_"+side+"_Forearm");
  if(!arm||!elbow)continue;
  obj.updateMatrixWorld(true);
  const old=elbow.getWorldPosition(new THREE.Vector3()).sub(arm.getWorldPosition(new THREE.Vector3())).normalize();
  const desired=new THREE.Vector3(old.x*.14,-1,old.z*.14).normalize();
  const delta=new THREE.Quaternion().setFromUnitVectors(old,desired),world=arm.getWorldQuaternion(new THREE.Quaternion()),parent=arm.parent.getWorldQuaternion(new THREE.Quaternion());
  arm.quaternion.copy(parent.invert().multiply(delta.multiply(world)));obj.updateMatrixWorld(true);
  // Relaxed interview stance: forearms come forward instead of hanging rigidly.
  const wrist=obj.getObjectByName("Bip01_"+side+"_Hand");
  if(wrist){
   const from=wrist.getWorldPosition(new THREE.Vector3()).sub(elbow.getWorldPosition(new THREE.Vector3())).normalize();
   const handDirection=new THREE.Vector3(from.x*.15,-.23,.97).normalize();
   const turn=new THREE.Quaternion().setFromUnitVectors(from,handDirection);
   const elbowWorld=elbow.getWorldQuaternion(new THREE.Quaternion()),elbowParent=elbow.parent.getWorldQuaternion(new THREE.Quaternion());
   elbow.quaternion.copy(elbowParent.invert().multiply(turn.multiply(elbowWorld)));obj.updateMatrixWorld(true);
  }
 }
}
export async function createInterviewer(host,identity,signal){
 if(!host||!["alex","maya"].includes(identity)||signal.aborted||document.hidden)return null;
 const uri=asset(identity==="maya"?"female.glb":"male.glb");
 const layer=document.createElement("div");layer.className="ic-avatar3d-layer";layer.setAttribute("aria-hidden","true");
 let renderer=null,obj=null,scene=null,camera=null,background=null,resizeObserver=null,intersection=null,raf=0,destroyed=false,last=0,frame=0,head,base,morphs=[],rig=null,eye,forward,height=1,visible=true;
 const motion=createSpeechMotion(),face=createFaceMotion(identity==="maya"?17:9),attention=createAttentionMotion();
 const room=host.closest("main[data-guest]"),cameraStage=document.querySelector(".call-stage");
 const light=matchMedia("(max-width: 600px)").matches||(navigator.deviceMemory&&navigator.deviceMemory<=4);
 const retiredTextures=new Set(),seenMaterials=new Set();
 const budget=createFrameBudget(!!light),renderClock=createRenderClock(),levels=Object.fromEntries(names.map(name=>[name,0]));
 let quality=budget.mode,framing="auto";
 let lip=null,source=null,audioEpoch=0,open=.8,width=16,voiceActive=false,warm=null;
 function phase(){return conversationPhase(room?.dataset||host.dataset,lip?voiceActive:host.dataset.speaking==="true")}
 function releaseUnit(unit){if(unit){try{unit.stop();unit.disconnect()}catch{}}}
 function discardWarm(){const old=warm;warm=null;old?.promise.then(releaseUnit).catch(()=>{})}
 const q=new THREE.Quaternion(),rotation=new THREE.Euler(),reduce=matchMedia("(prefers-reduced-motion: reduce)");
 function set(key,val){for(const node of morphs){const i=node.morphTargetDictionary[key];if(i!==undefined)node.morphTargetInfluences[i]=Math.max(0,Math.min(1,val))}}
 function clearVisemes(){for(const name of names){levels[name]=0;set(name,0)}set("jawOpen",0);set("mouthFunnel",0);set("cheekSquintLeft",0);set("cheekSquintRight",0)}
 function stopAudio(keepWarm=false){
  if(!keepWarm)discardWarm();audioEpoch++;voiceActive=false;delete host.dataset.avatarLipSync;const old=lip;lip=null;
  if(old){try{source?.disconnect(old)}catch{}try{old.stop();old.disconnect()}catch{}}
  source=null;open=.8;width=16;clearVisemes();
 }
 function dispose(){
  if(destroyed)return;destroyed=true;stopAudio();cancelAnimationFrame(raf);resizeObserver?.disconnect();intersection?.disconnect();
  document.removeEventListener("visibilitychange",visibility);signal.removeEventListener("abort",dispose);
  delete host.dataset.avatarDetail;layer.remove();disposeScene(obj);obj=null;for(const texture of retiredTextures){texture.dispose()}retiredTextures.clear();if(background?.isTexture)background.dispose();background=null;
  if(renderer){renderer.dispose();try{renderer.forceContextLoss()}catch{}}
 }
 function fallback(){if(!destroyed){host.dataset.avatarMode="fallback";dispose()}}
 function size(){
  if(destroyed||!renderer||!camera)return;
  const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight),large=Math.min(w,h)>=235,medium=Math.min(w,h)>=130;
  const close=framing==="portrait",upper=framing==="upper-body";
  const aim=eye.clone();aim.y-=height*(upper?.16:close?(identity==="maya"?.027:.043):large?.082:medium?.063:.035);
  const distance=height*(upper?.88:close?(identity==="maya"?.49:.43):large?.64:medium?.56:identity==="maya"?.49:.46);
  camera.position.copy(aim).addScaledVector(forward,distance);camera.position.y+=height*.016;camera.lookAt(aim);
  // On a small high-DPI canvas extra pixels have limited visual benefit.
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,quality==="light"?1:1.5));
  renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
  if(visible&&!document.hidden)draw(performance.now(),16);
 }
 function draw(t,dt){
  if(destroyed||!head)return;
  if(lip)lip.update(dt);
  const speaking=lip?voiceActive:host.dataset.speaking==="true",quiet=reduce.matches;
  const signal=lip?Math.max(0,Math.min(1,Object.entries(levels).reduce((sum,[name,value])=>name==='viseme_sil'?sum:sum+value,0))):Math.max(0,Math.min(1,(open-.8)/9.2));
  // Native visemes already contain jaw motion: never stack a second jaw shape.
  if(lip){set("jawOpen",0);set("mouthFunnel",0)}
  else{set("jawOpen",speaking?Math.max(0,Math.min(.44,(open-.8)/17)):0);set("mouthFunnel",speaking?Math.max(0,Math.min(.2,(16-width)/22)):0)}
  const currentPhase=phase(),f=face.sample(t,speaking,signal,quiet),a=attention.sample(t,currentPhase,quiet);
  if(host.dataset.avatarPhase!==currentPhase)host.dataset.avatarPhase=currentPhase;
  set("eyeBlinkLeft",f.blink);set("eyeBlinkRight",f.blink);
  set("eyeSquintLeft",.035);set("eyeSquintRight",.03);
  set("eyeLookInLeft",Math.max(0,f.gazeX));set("eyeLookOutRight",Math.max(0,f.gazeX));
  set("eyeLookOutLeft",Math.max(0,-f.gazeX));set("eyeLookInRight",Math.max(0,-f.gazeX));
  set("eyeLookUpLeft",Math.max(0,f.gazeY));set("eyeLookUpRight",Math.max(0,f.gazeY));
  set("eyeLookDownLeft",Math.max(0,-f.gazeY));set("eyeLookDownRight",Math.max(0,-f.gazeY));
  set("mouthSmileLeft",f.smile);set("mouthSmileRight",f.smile*.92);
  set("cheekSquintLeft",f.cheek);set("cheekSquintRight",f.cheek*.94);
  set("browInnerUp",f.brow);set("browOuterUpLeft",f.brow*.57);set("browOuterUpRight",f.brow*.49);
  rotation.set(f.headPitch+a.pitch,f.headYaw+a.yaw,f.headRoll);q.setFromEuler(rotation);head.quaternion.copy(base).multiply(q);
  rig?.apply(motion.sample(t,speaking,signal,quiet));
  renderer.render(scene,camera);
 }
 function syncRendering(){
  cancelAnimationFrame(raf);raf=0;last=0;renderClock.reset();budget.reset();
  if(!destroyed&&visible&&!document.hidden)raf=requestAnimationFrame(tick);
 }
 function tick(t){
  if(destroyed||document.hidden||!visible){raf=0;return}
  raf=requestAnimationFrame(tick);
  const interval=renderInterval(quality,phase(),cameraStage?.dataset.cameraReady==="true");
  const span=renderClock.step(t,interval);if(span===null)return;
  last=t;frame++;
  if(frame>25){
   const next=budget.sample(Math.max(1,span-Math.max(0,interval-(quality==="light"?40:1000/30))));
   if(next==="fallback"){fallback();return}
   if(next!==quality){quality=next;renderClock.reset();size();last=t;return}
  }
  draw(t,Math.min(100,span));
 }
 function visibility(){syncRendering()} // pause rendering only; do not disconnect the audible source.
 function prepareAudio(context){
  if(destroyed||!context||context.state==="closed")return Promise.resolve(null);
  if(warm?.context===context)return warm.promise;
  discardWarm();
  const ticket={context,promise:null};
  ticket.promise=(async()=>{
   let unit=null;
   try{
    const HeadAudio=await prepare(context);
    if(destroyed||context.state==="closed")return null;
    unit=new HeadAudio(context,{visemeMinMs:85,visemeRampMs:75,parameterData:{silMode:0,vadGateActiveDb:-45,vadGateInactiveDb:-55}});
    await unit.loadModel(asset("model-en-mixed.bin"));
    if(destroyed||context.state==="closed"){releaseUnit(unit);return null}
    return unit;
   }catch{releaseUnit(unit);return null}
  })();
  warm=ticket;return ticket.promise;
 }
 async function attachAudio(context,node){
  if(destroyed||!context||!node)return false;
  const ready=prepareAudio(context);warm=null;stopAudio(true);
  const owned=audioEpoch;source=node;voiceActive=false;host.dataset.avatarLipSync="preparing";
  const unit=await ready;
  if(!unit){if(audioEpoch===owned)host.dataset.avatarLipSync="fallback";return false}
  if(destroyed||audioEpoch!==owned||source!==node||context.state==="closed"){releaseUnit(unit);return false}
  try{
   unit.onvalue=(key,val)=>{if(lip===unit&&names.includes(key)&&Number.isFinite(val)){levels[key]=Math.max(0,Math.min(1,val));set(key,levels[key]);if(key!=="viseme_sil"&&val>.05){host.dataset.avatarLipSync="audio";voiceActive=true}}};
   unit.onstarted=()=>{if(lip===unit){motion.onset(performance.now());voiceActive=true}};
   unit.onended=()=>{if(lip===unit){voiceActive=false;clearVisemes()}};
   unit.onprocessorerror=()=>{if(lip===unit)stopAudio()};
   clearVisemes();lip=unit;node.connect(unit);unit.start();return true;
  }catch{try{node.disconnect(unit)}catch{}releaseUnit(unit);if(lip===unit)lip=null;if(audioEpoch===owned)host.dataset.avatarLipSync="fallback";return false}
 }

 try{
  const response=await fetch(uri,{signal,cache:"force-cache"});if(!response.ok)throw Error("avatar asset");
  const bytes=await response.arrayBuffer();if(signal.aborted||bytes.byteLength>5*1024*1024)throw Error("avatar bound");
  const loader=new GLTFLoader();
  // Use the browser's image decoder rather than ImageBitmapLoader's blob fetch:
  // image-src permits local blob textures, connect-src stays strictly same-origin.
  loader.register(parser=>{parser.textureLoader=new THREE.TextureLoader(parser.options.manager);return {name:"IC_LOCAL_TEXTURES"}});
  const gltf=await loader.parseAsync(bytes,asset(""));
  obj=gltf.scene;if(signal.aborted){disposeScene(obj);return null}
  obj.updateMatrixWorld(true);relaxArms(obj);
  head=obj.getObjectByName("Head");const left=obj.getObjectByName("Bip01_LEye"),right=obj.getObjectByName("Bip01_REye");
  if(!head||!left||!right)throw Error("avatar rig");
  base=head.quaternion.clone();
  obj.traverse(node=>{
   if(node.morphTargetDictionary)morphs.push(node);
   if(node.isMesh){node.frustumCulled=false;for(const mat of (Array.isArray(node.material)?node.material:[node.material]))if(mat?.isMeshStandardMaterial&&!seenMaterials.has(mat)){seenMaterials.add(mat);mat.metalness=0;mat.roughness=/eye/i.test(mat.name)?.3:.78;
    // Female studio grade: preserve the original albedo and facial geometry.
    if(/^(f020|m005)_head$/.test(mat.name)){mat.roughness=.83;mat.normalScale?.set(.84,.84);for(const texture of refineHeadMaterial(THREE,mat,!light))retiredTextures.add(texture)}}}
  });
  if(!morphs.some(m=>m.morphTargetDictionary.viseme_aa!==undefined))throw Error("avatar mouth rig");
  host.dataset.avatarDetail=retiredTextures.size?"skin-detail":"standard";
  scene=new THREE.Scene();background=studioBackground();scene.background=background;scene.add(obj);
  scene.add(new THREE.HemisphereLight(0xfaf7f2,0x777780,1.65));
  eye=left.getWorldPosition(new THREE.Vector3()).add(right.getWorldPosition(new THREE.Vector3())).multiplyScalar(.5);
  forward=eye.clone().sub(head.getWorldPosition(new THREE.Vector3()));forward.y=0;if(forward.length()<.001)forward.set(0,0,1);forward.normalize();
  rig=createSpeechRig(THREE,obj,forward);
  if(identity==="maya"){
   // Same-origin bounded garment download, only for the female identity.
   const cloth=await fetch(asset("ensemble-scarf.glb"),{signal,cache:"force-cache"});
   if(!cloth.ok)throw Error("female garment asset");
   const clothBytes=await cloth.arrayBuffer();
   if(signal.aborted||clothBytes.byteLength>512*1024)throw Error("female garment bound");
   const ensemble=await loader.parseAsync(clothBytes,asset(""));
   if(signal.aborted){disposeScene(ensemble.scene);throw Error("female garment cancelled")}
   try{addFemaleHijab(THREE,obj,head,forward,ensemble)}catch(e){disposeScene(ensemble.scene);throw e}
  }
  if(signal.aborted)throw Error("avatar cancelled");
  const box=new THREE.Box3().setFromObject(obj);height=box.max.y-box.min.y;
  camera=new THREE.PerspectiveCamera(33,1,.01,100);
  const key=new THREE.DirectionalLight(0xfff6ed,1.65);key.position.copy(eye).addScaledVector(forward,height*2).add(new THREE.Vector3(height*.8,height*.85,0));scene.add(key);
  const fill=new THREE.DirectionalLight(0xf1f5ff,1.18);fill.position.copy(eye).addScaledVector(forward,height).add(new THREE.Vector3(-height,height*.5,0));scene.add(fill);
  const rim=new THREE.DirectionalLight(0xe2ecff,.45);rim.position.copy(eye).addScaledVector(forward,-height).add(new THREE.Vector3(-height*.25,height,0));scene.add(rim);
  renderer=new THREE.WebGLRenderer({alpha:false,antialias:true,powerPreference:"low-power"});
  renderer.setPixelRatio(Math.min(devicePixelRatio||1,quality==="light"?1:1.5));renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;
  renderer.domElement.addEventListener("webglcontextlost",fallback,{once:true});
  layer.append(renderer.domElement);host.append(layer);
  signal.addEventListener("abort",dispose,{once:true});
  resizeObserver=new ResizeObserver(size);resizeObserver.observe(host);size();
  document.addEventListener("visibilitychange",visibility);
  if(typeof IntersectionObserver==="function"){
   intersection=new IntersectionObserver(entries=>{const next=entries[0]?.isIntersecting!==false;if(next!==visible){visible=next;syncRendering()}},{rootMargin:"120px"});
   intersection.observe(host);
  }
  syncRendering();
  return {dispose,stopAudio,attachAudio,setFraming(mode){if(!destroyed&&["auto","portrait","upper-body"].includes(mode)){framing=mode;size()}},prepareAudio,pose(w,h){width=Number(w)||16;open=Number(h)||.8}};
 }catch{dispose();return null}
}
