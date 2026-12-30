const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path");
const code=fs.readFileSync(path.join(__dirname,"../app/static/cloud-voice.js"),"utf8");
let unlock,decoded,sourceStarts=0,starts=0,errors=0;
const resume=new Promise(resolve=>unlock=resolve),decode=new Promise(resolve=>decoded=resolve);
class AudioContext{
  constructor(){this.state="suspended";}
  resume(){return resume.then(()=>{this.state="running";});}
  decodeAudioData(){return decode;}
  createBufferSource(){return {playbackRate:{},connect(){},disconnect(){},start(){sourceStarts++;},stop(){}};}
  createAnalyser(){return {fftSize:256,connect(){},disconnect(){},getFloatTimeDomainData(){}};}
}
const win={AudioContext,MediaRecorder:class{},ICAvatar:{stop(){}}};
const flush=()=>new Promise(resolve=>setImmediate(resolve));
const fetch=async url=>url.includes("capabilities")?{ok:true,json:async()=>({enabled:true})}:{ok:true,arrayBuffer:async()=>new ArrayBuffer(2)};
vm.runInNewContext(code,{window:win,document:{getElementById:id=>id==="guest-setup"?{}:null,querySelector:()=>null},navigator:{mediaDevices:{}},fetch,AbortController,setTimeout,clearTimeout,requestAnimationFrame:()=>1,cancelAnimationFrame(){}});
(async()=>{
  const player=win.ICCloudVoice.preview("cloud:austin",1,{start(){starts++;},error(){errors++;}});
  const running=player.begin();await flush();decoded({});await flush();
  player.stop();unlock();await running;
  assert.equal(sourceStarts,0,"cancelled playback may not start after AudioContext resumes");
  assert.equal(starts,0);assert.equal(errors,0);
  console.log("HOSTED PLAYBACK: cancel during AudioContext resume PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
