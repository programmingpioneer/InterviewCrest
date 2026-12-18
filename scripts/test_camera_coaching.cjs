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
function harness(){
 let resolve,reject,clock=0,ids=0;
 const timers=new Map(),listeners={};
 const el=()=>({textContent:"",dataset:{},hidden:true,disabled:false,handlers:{},setAttribute(){},addEventListener(k,f){this.handlers[k]=f;}});
 const stage=el(),video=el(),button=el(),status=el();
 video.play=()=>Promise.resolve();
 const map={".call-stage":stage,"#camera-preview":video,"#camera-toggle":button,"#camera-status":status};
 const devices={getUserMedia(options){assert.equal(options.audio,false);return new Promise((r,j)=>{resolve=r;reject=j;});}};
 vm.runInNewContext(code,{document:{hidden:false,querySelector:k=>map[k]},navigator:{mediaDevices:devices},window:{addEventListener(k,f){listeners[k]=f;}},setTimeout(fn,ms){timers.set(++ids,{fn,ms});return ids;},clearTimeout:id=>timers.delete(id)});
 return {video,button,status,click:()=>button.handlers.click(),resolve:s=>resolve(s),reject:()=>reject(Error("denied")),suspend:()=>listeners["ic:voice-suspend"](),expire(){const t=[...timers.values()][0];assert.equal(t.ms,15000);t.fn();}};
}
function sample(){
 const track={readyState:"live",stopped:false,handlers:{},stop(){this.stopped=true;},addEventListener(k,f){this.handlers[k]=f;}};
 return {track,getTracks:()=>[track],getVideoTracks:()=>[track]};
}
(async()=>{
 let h=harness(),p=h.click(),s=sample();
 h.resolve(s);await p;assert.equal(h.video.hidden,false);assert.equal(h.video.srcObject,s);
 await h.click();assert.equal(s.track.stopped,true);assert.equal(h.video.srcObject,null);
 h=harness();p=h.click();await h.click();s=sample();h.resolve(s);await p;assert.equal(s.track.stopped,true);assert.equal(h.video.hidden,true);
 h=harness();p=h.click();h.expire();s=sample();h.resolve(s);await p;assert.equal(s.track.stopped,true);
 h=harness();p=h.click();h.reject();await p;assert.match(h.status.textContent,/permission denied/);
 h=harness();p=h.click();s=sample();h.resolve(s);await p;h.suspend();assert.equal(s.track.stopped,true);assert.equal(h.video.hidden,true);
 h=harness();p=h.click();s=sample();h.resolve(s);await p;s.track.handlers.ended();assert.equal(h.video.srcObject,null);
 console.log("CAMERA FIXTURES: brightness, permission denial, cancellation, timeout, late-stream disposal, suspend and disconnect PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
