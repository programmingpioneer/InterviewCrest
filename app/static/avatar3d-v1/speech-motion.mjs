/* Local conversational motion driven only by interviewer playback, never candidate input. */
const clamp=(x,min=0,max=1)=>Number.isFinite(x)?Math.max(min,Math.min(max,x)):min;
const smooth=(a,b,dt,ms)=>a+(b-a)*(1-Math.exp(-Math.max(0,dt)/ms));
const pulse=(elapsed,duration)=>elapsed>=0&&elapsed<duration?Math.sin(Math.PI*elapsed/duration)**2:0;
const zero=()=>({chestPitch:0,chestRoll:0,leftShoulder:0,rightShoulder:0,leftArmPitch:0,rightArmPitch:0,leftArmRoll:0,rightArmRoll:0,leftElbow:0,rightElbow:0,leftWrist:0,rightWrist:0,leftFinger:0,rightFinger:0});
export function createSpeechMotion(){
 let last=null,phrase=-10000,previous=false,energy=0,side=-1,sequence=0,accent=0,sideBlend=0,variation=1;
 function onset(t){if(Number.isFinite(t)&&t-phrase>=1100){phrase=t;side=-side;sequence++}}
 function sample(t,speaking,strength,reduced=false){
  if(reduced){previous=false;energy=0;accent=0;sideBlend=0;variation=1;last=null;phrase=-10000;return zero()}
  if(!Number.isFinite(t))return zero();
  if(speaking&&!previous)onset(t);
  const target=speaking?clamp(strength):0;
  if(speaking&&t-phrase>2900+(sequence%3)*530&&target>.4)onset(t);
  const dt=last===null?33:Math.max(1,Math.min(1800,t-last));last=t;previous=!!speaking;
  energy=smooth(energy,target,dt,target>energy?125:280);
  const envelope=speaking?pulse(t-phrase,1150+(sequence%3)*180)*(.42+.58*energy):0;
  accent=smooth(accent,envelope,dt,speaking?100:210);
  // Transfer the gesture gradually rather than flipping residual pose at a phrase boundary.
  sideBlend=smooth(sideBlend,side,dt,155);
  variation=smooth(variation,sequence%3===0?.78:1,dt,180);
  const breath=Math.sin(t/2350)*.007,l=.63+.37*sideBlend,r=.63-.37*sideBlend;
  return {chestPitch:breath+.018*energy,chestRoll:sideBlend*.026*accent,
   leftShoulder:.014*energy+.050*l*accent,rightShoulder:.014*energy+.050*r*accent,
   leftArmPitch:.23*l*accent*variation,rightArmPitch:.23*r*accent*variation,
   leftArmRoll:.082*l*accent,rightArmRoll:.082*r*accent,
   leftElbow:.43*l*accent,rightElbow:.43*r*accent,
   leftWrist:.115*l*accent,rightWrist:.115*r*accent,
   leftFinger:.16*l*accent,rightFinger:.16*r*accent};
 }
 return {onset,sample};
}
export function createFaceMotion(seed=1){
 // Deterministic per-avatar variation; no sensor or inferred emotions.
 let rng=(seed>>>0)||1;
 const random=()=>{rng=(Math.imul(1664525,rng)+1013904223)>>>0;return rng/4294967296};
 let last=null,nextBlink=0,blinkStart=-10000,blinkDuration=190,nextGlance=0,glanceStart=-10000,glanceX=0,glanceY=0,gx=0,gy=0,energy=0,phrase=-10000,wasSpeaking=false,emphasisLevel=0,smileBlend=0;
 const still=()=>({blink:0,gazeX:0,gazeY:0,brow:0,cheek:0,smile:.035,headPitch:0,headYaw:0,headRoll:0});
 function sample(t,speaking,strength,reduced=false){
  if(reduced||!Number.isFinite(t)){last=null;energy=0;wasSpeaking=false;gx=gy=0;emphasisLevel=smileBlend=0;return still()}
  if(last===null||t<last){nextBlink=t+1000+random()*1100;nextGlance=t+2300+random()*2300;blinkStart=glanceStart=-10000;phrase=-10000}
  const dt=last===null?33:Math.max(1,Math.min(1000,t-last));last=t;
  if(t>=nextBlink){blinkStart=t;blinkDuration=190+random()*100;nextBlink=t+2350+random()*2800}
  if(t>=nextGlance){glanceStart=t;glanceX=(random()>.5?1:-1)*(.035+random()*.055);glanceY=(random()-.5)*.07;nextGlance=t+3600+random()*4200}
  const blinkTime=(t-blinkStart)/blinkDuration;
  const blink=blinkTime>=0&&blinkTime<1?Math.sin(Math.PI*blinkTime)**1.12:0;
  const glance=pulse(t-glanceStart,600);
  gx=smooth(gx,glanceX*glance,dt,95);gy=smooth(gy,glanceY*glance,dt,100);
  if(speaking&&!wasSpeaking)phrase=t;wasSpeaking=!!speaking;
  energy=smooth(energy,speaking?clamp(strength):0,dt,140);
  emphasisLevel=smooth(emphasisLevel,speaking?pulse(t-phrase,980):0,dt,115);
  smileBlend=smooth(smileBlend,speaking?1:0,dt,155);
  return {blink,gazeX:gx,gazeY:gy,brow:.023+.10*energy+.06*emphasisLevel,
   cheek:.011+.048*energy,smile:(.035+.038*(1-energy))*(1-.48*smileBlend),headPitch:.012*Math.sin(t/2800)+.043*emphasisLevel,
   headYaw:.018*Math.sin(t/3900)+gx*.24,headRoll:.011*Math.sin(t/3400)};
 }
 return {sample};
}
export function createFrameBudget(initialLight=false){
 let mode=initialLight?"light":"high",slow=0;
 return {sample(span){
  if(!Number.isFinite(span)||span<=0)return mode;
  const threshold=mode==="high"?78:145;
  slow=span>threshold?slow+1:Math.max(0,slow-1);
  if(slow>=18){mode=mode==="high"?"light":"fallback";slow=0}
  return mode;
 },reset(){slow=0},get mode(){return mode}};
}
export function createSpeechRig(THREE,obj,forward){
 const up=new THREE.Vector3(0,1,0),right=up.clone().cross(forward).normalize(),q=new THREE.Quaternion();
 function bone(names){for(const n of names){const b=obj.getObjectByName(n);if(b)return b}return null}
 function joint(names,axis=right){
  const b=bone(names);if(!b?.parent)return null;
  const inverse=b.parent.getWorldQuaternion(new THREE.Quaternion()).invert();
  return {b,base:b.quaternion.clone(),pitch:axis.clone().applyQuaternion(inverse),roll:forward.clone().applyQuaternion(inverse)};
 }
 const chest=joint(["Bip01_Spine2","mixamorigSpine2","Spine2"]),
 leftShoulder=joint(["Bip01_L_Clavicle","mixamorigLeftShoulder","LeftShoulder"]),rightShoulder=joint(["Bip01_R_Clavicle","mixamorigRightShoulder","RightShoulder"]),
 leftArm=joint(["Bip01_L_UpperArm","mixamorigLeftArm","LeftArm"]),rightArm=joint(["Bip01_R_UpperArm","mixamorigRightArm","RightArm"]),
 leftElbow=joint(["Bip01_L_Forearm","mixamorigLeftForeArm","LeftForeArm"]),rightElbow=joint(["Bip01_R_Forearm","mixamorigRightForeArm","RightForeArm"]),
 leftHand=joint(["Bip01_L_Hand","mixamorigLeftHand"]),rightHand=joint(["Bip01_R_Hand","mixamorigRightHand"]);
 function fingers(side){
  const prefix="Bip01_"+side+"_Finger",first=bone([prefix+"1"]),last=bone([prefix+"4"]);
  if(!first||!last)return [];
  const span=last.getWorldPosition(new THREE.Vector3()).sub(first.getWorldPosition(new THREE.Vector3())).normalize();
  if(span.lengthSq()<.5)return [];
  const result=[];for(let finger=1;finger<=4;finger++)for(const suffix of ["","1","2"]){const j=joint([prefix+finger+suffix],span);if(j)result.push(j)}
  return result;
 }
 const leftDigits=fingers("L"),rightDigits=fingers("R");
 function set(j,pitch=0,roll=0){if(!j)return;j.b.quaternion.copy(j.base);if(pitch)j.b.quaternion.premultiply(q.setFromAxisAngle(j.pitch,pitch));if(roll)j.b.quaternion.premultiply(q.setFromAxisAngle(j.roll,roll))}
 return {apply(p){
  set(chest,-p.chestPitch,p.chestRoll);
  set(leftShoulder,0,p.leftShoulder);set(rightShoulder,0,-p.rightShoulder);
  set(leftArm,-p.leftArmPitch,p.leftArmRoll);set(rightArm,-p.rightArmPitch,-p.rightArmRoll);
  set(leftElbow,-p.leftElbow);set(rightElbow,-p.rightElbow);
  set(leftHand,p.leftWrist,p.leftWrist*.25);set(rightHand,p.rightWrist,-p.rightWrist*.25);
  for(const j of leftDigits)set(j,p.leftFinger*.45);for(const j of rightDigits)set(j,-p.rightFinger*.45);
 }};
}

/* Visual turn awareness: no candidate content or biometric signals. */
export function conversationPhase(state={},speaking=false){
 if(speaking)return "speaking";
 if(state.recovering==="true"||state.callState==="paused"||state.callState==="completed")return "idle";
 if(state.saving==="true"||state.waiting==="true"||state.playbackState==="starting"||state.callPhase==="finalizing")return "thinking";
 if(state.callState==="active"&&state.listening==="true"&&state.muted!=="true")return "listening";
 return "idle";
}
export function createAttentionMotion(){
 let previous="idle",last=null,next=Infinity,start=-10000,sequence=0,pitch=0,yaw=0,thinkingStart=0;
 return {sample(t,phase,reduced=false){
  if(reduced||!Number.isFinite(t)){previous="idle";last=null;pitch=yaw=0;next=Infinity;return {pitch:0,yaw:0}}
  if(phase!==previous||last===null||t<last){next=phase==="listening"?t+2100:Infinity;start=-10000;thinkingStart=t;previous=phase}
  const dt=last===null?33:Math.max(1,Math.min(1000,t-last));last=t;
  if(phase==="listening"&&t>=next){start=t;next=t+3900+(sequence++%3)*1100}
  const target=phase==="listening"?.057*pulse(t-start,680):phase==="thinking"?-.018*pulse(t-thinkingStart,1000):0;
  pitch=smooth(pitch,target,dt,90);yaw=smooth(yaw,phase==="thinking"?.025*pulse(t-thinkingStart,1100):0,dt,130);
  return {pitch,yaw};
 }};
}
export function renderInterval(quality,phase,cameraActive){
 if(phase==="speaking")return quality==="light"?40:1000/30;
 return quality==="light"?(cameraActive?50:40):(cameraActive?50:1000/30);
}

/* Deadline-based pacing avoids quantizing 25fps down to 20fps at 60Hz.
   Never replay missed frames after a busy or backgrounded browser. */
export function createRenderClock(){
 let last=null,next=null,previousInterval=null;
 return {reset(){last=next=previousInterval=null},step(now,interval){
  if(!Number.isFinite(now)||!Number.isFinite(interval)||interval<=0)return null;
  if(last===null||now<last){last=now;next=now+interval;previousInterval=interval;return interval}
  if(interval!==previousInterval){next=last+interval;previousInterval=interval}
  if(now+.25<next)return null;
  const span=now-last;last=now;
  if(now-next>interval*2)next=now+interval;
  else next+=interval*Math.max(1,Math.floor((now-next+.25)/interval)+1);
  return span;
 }};
}
