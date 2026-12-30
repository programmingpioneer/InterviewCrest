const assert=require("node:assert/strict");
const brightness=require("../app/static/camera-coaching.js");
assert.equal(brightness(new Uint8ClampedArray([0,0,0,255])),"dim");
assert.equal(brightness(new Uint8ClampedArray([128,128,128,255])),"moderate");
assert.equal(brightness(new Uint8ClampedArray([255,255,255,255])),"bright");
assert.equal(brightness(new Uint8ClampedArray([55,55,55,255])),"moderate");
assert.equal(brightness(new Uint8ClampedArray([215,215,215,255])),"moderate");
assert.equal(brightness([]),null);
assert.equal(brightness([1,2,3]),null);
const vm=require("node:vm"),fs=require("node:fs"),path=require("node:path");
const code=fs.readFileSync(path.join(__dirname,"../app/static/camera-preview.js"),"utf8");
function harness({required=false,room=false}={}){
 let resolve,reject,ids=0;
 const timers=new Map(),listeners={},events=[];
 const el=()=>({textContent:"",dataset:{},hidden:true,disabled:false,handlers:{},attributes:{},setAttribute(k,v){this.attributes[k]=v},addEventListener(k,f){this.handlers[k]=f}});
 const stage=el(),video=el(),button=el(),status=el(),frame=el();
 if(required)stage.dataset.cameraRequired="true";
 if(room){stage.dataset.guest="fixture-session";stage.dataset.callState="active";}
 const label=el();button.querySelector=selector=>selector==="[data-device-label]"?label:null;
 const classes=new Set();
 status.classList={add:name=>classes.add(name),remove:name=>classes.delete(name),toggle(name,on){if(on)classes.add(name);else classes.delete(name)}};
 video.readyState=2;video.videoWidth=640;video.videoHeight=480;video.play=()=>Promise.resolve();
 const map={".call-stage":stage,"#camera-preview":video,"#camera-toggle":button,"#camera-status":status};
 const devices={getUserMedia(options){assert.equal(options.audio,false);return new Promise((r,j)=>{resolve=r;reject=j;});}};
 const win={addEventListener(k,f){listeners[k]=f;},dispatchEvent(e){events.push(e.type)}};
 vm.runInNewContext(code,{document:{hidden:false,querySelector:k=>map[k],getElementById:k=>k==="camera-frame"?frame:null,createElement(tag){assert.equal(tag,"canvas");return {width:0,height:0,getContext(kind){assert.equal(kind,"2d");return {drawImage(){},clearRect(){},getImageData(){return {data:new Uint8ClampedArray(24*16*4)}}}}}}},performance:{now:()=>0},navigator:{mediaDevices:devices},window:win,Event:class{constructor(type){this.type=type}},sessionStorage:{getItem:()=>null},setTimeout(fn,ms){timers.set(++ids,{fn,ms});return ids;},clearTimeout:id=>timers.delete(id),clearInterval:id=>timers.delete(id)});
 return {video,frame,button,label,status,classes,stage,win,events,click:()=>button.handlers.click(),resolve:s=>resolve(s),reject:()=>reject(Object.assign(Error("denied"),{name:"NotAllowedError"})),suspend:()=>listeners["ic:voice-suspend"](),expire(){const t=[...timers.values()][0];assert.equal(t.ms,15000);t.fn();}};
}
function sample(){
 const track={readyState:"live",stopped:false,handlers:{},stop(){this.stopped=true;this.readyState="ended"},addEventListener(k,f){this.handlers[k]=f;}};
 return {track,getTracks:()=>[track],getVideoTracks:()=>[track]};
}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 let h=harness(),s=sample();h.click();assert.equal(h.label.textContent,"Checking camera...");h.resolve(s);await flush();
 assert.equal(h.video.hidden,false);assert.equal(h.video.srcObject,s);assert.equal(h.frame.hidden,false);assert.equal(h.label.textContent,"Disable camera");
 h.click();assert.equal(s.track.stopped,true);assert.equal(h.video.srcObject,null);assert.equal(h.frame.hidden,true);
 h=harness();h.click();h.click();s=sample();h.resolve(s);await flush();assert.equal(s.track.stopped,true);assert.equal(h.video.hidden,true);
 h=harness();h.click();h.expire();s=sample();h.resolve(s);await flush();assert.equal(s.track.stopped,true);
 h=harness();h.click();h.reject();await flush();assert.match(h.status.textContent,/permission denied/);assert.equal(h.classes.has("device-problem"),true);
 h=harness();h.click();s=sample();h.resolve(s);await flush();h.suspend();assert.equal(s.track.stopped,true);assert.equal(h.video.hidden,true);
 h=harness();h.click();s=sample();h.resolve(s);await flush();s.track.handlers.ended();assert.equal(h.video.srcObject,null);
 h=harness({required:true,room:true});const ready=h.win.ICCamera.ensure();s=sample();h.resolve(s);assert.equal(await ready,true);
 assert.equal(h.win.ICCamera.ready(),true);h.click();assert.equal(s.track.stopped,false);s.track.handlers.ended();assert.equal(h.win.ICCamera.ready(),false);
 assert.ok(h.events.includes("ic:camera-lost"));assert.equal(s.track.stopped,true);
 console.log("CAMERA FIXTURES: brightness, permission denial, cancellation, timeout, late-stream disposal, suspend, disconnect and required-camera loss PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
