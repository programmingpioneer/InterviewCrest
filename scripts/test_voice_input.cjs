const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
const path=require("node:path");
const createTurns=require("../app/static/voice-turns.js");
const code=fs.readFileSync(path.join(__dirname,"../app/static/voice-input.js"),"utf8");
function harness(available=()=>Promise.resolve("available")){
 let id=0,clock=0,instances=[],events=[];
 const timers=new Map(),listeners={};
 const el=()=>({disabled:false,readOnly:false,value:"",textContent:"",dataset:{},handlers:{},setAttribute(){},addEventListener(k,f){this.handlers[k]=f;},dispatchEvent(){}});
 const toggle=el(),notice=el(),answer=el(),submit=el(),stage=el();
 class Recognition{
  static available(options){assert.equal(options.processLocally,true);return available();}
  get processLocally(){return this.local;}
  set processLocally(v){this.local=v;}
  constructor(){instances.push(this);}
  start(){assert.equal(this.processLocally,true);this.started=true;}
  stop(){this.stopped=true;}
  abort(){this.aborted=true;}
 }
 const turns=createTurns();
 const window={icVoiceTurns:turns,SpeechRecognition:Recognition,addEventListener(k,f){listeners[k]=f;},dispatchEvent(e){events.push(e);}};
 const map={"#dictate-answer":toggle,"#dictation-status":notice,"#answer":answer,"#answer-form button[type=submit]":submit,".call-stage":stage};
 const ctx={window,document:{hidden:false,querySelector:k=>map[k]},performance:{now:()=>clock},
  setTimeout:(fn,ms)=>{timers.set(++id,{fn,ms});return id;},clearTimeout:n=>timers.delete(n),
  MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type;}},CustomEvent:class{constructor(type,opts){this.type=type;this.detail=opts.detail;}}};
 vm.runInNewContext(code,ctx);
 return {turns,toggle,notice,answer,submit,instances,events,click:()=>toggle.handlers.click(),
  fire(ms){const t=[...timers].find(([,v])=>v.ms===ms);assert.ok(t,"timer "+ms);timers.delete(t[0]);clock+=ms;t[1].fn();},
  suspend(){turns.suspend();listeners["ic:voice-suspend"]();},resume(){turns.resume();}};
}
function result(r,text){r.onresult({results:[Object.assign([{transcript:text}],{isFinal:true})]});}
(async()=>{
 let resolve;
 let h=harness(()=>new Promise(r=>resolve=r));
 const waiting=h.click();
 assert.equal(h.answer.readOnly,true);assert.equal(h.turns.acquire("playback"),null);
 h.fire(8000);assert.equal(h.answer.readOnly,false);assert.equal(h.turns.state(),"idle");
 resolve("available");await waiting;assert.equal(h.instances.length,0);
 h=harness();await h.click();let r=h.instances[0];h.fire(8000);
 assert.equal(r.aborted,true);assert.equal(h.submit.disabled,false);
 h=harness();h.answer.value="Existing text";await h.click();r=h.instances[0];r.onstart();
 result(r,"My answer");assert.equal(h.answer.value,"Existing text My answer");
 await h.click();assert.equal(r.stopped,true);assert.equal(h.submit.disabled,true);
 r.onend();assert.equal(h.submit.disabled,false);assert.equal(h.events.length,1);
 h=harness();await h.click();r=h.instances[0];r.onstart();result(r,"Saved draft");h.fire(60000);h.fire(3000);
 assert.equal(r.aborted,true);assert.equal(h.answer.value,"Saved draft");assert.equal(h.turns.state(),"idle");
 h=harness();await h.click();r=h.instances[0];r.onstart();const stale=r.onresult;
 h.suspend();h.resume();await h.click();h.instances[1].onstart();
 stale({results:[Object.assign([{transcript:"stale"}],{isFinal:true})]});
 assert.equal(h.answer.value,"");assert.equal(r.aborted,true);
 h.instances[1].onerror();assert.equal(h.answer.readOnly,false);
 h=harness();await h.click();r=h.instances[0];r.onstart();result(r,"x".repeat(4100));r.onend();
 assert.equal(h.answer.value.length,4000);assert.equal(h.events.length,0);
 h=harness(()=>Promise.resolve("downloadable"));await h.click();assert.equal(h.instances.length,0);assert.equal(h.turns.state(),"idle");
 console.log("DICTATION FIXTURE QA: availability/start/stop watchdogs, editable text, suspension, stale callbacks, length cap and missing pack PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
