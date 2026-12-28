const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
const path=require("node:path");
const createTurns=require("../app/static/voice-turns.js");
const code=fs.readFileSync(path.join(__dirname,"../app/static/voice-input.js"),"utf8");
function harness(available=()=>Promise.resolve("available"),guest=false){
 let id=0,clock=0,instances=[],events=[];
 const timers=new Map(),listeners={};
 const el=()=>({disabled:false,readOnly:false,value:"",textContent:"",dataset:{},handlers:{},setAttribute(){},addEventListener(k,f){this.handlers[k]=f;},dispatchEvent(){}});
 const toggle=el(),notice=el(),answer=el(),submit=el(),stage=el(),main=stage,send=el();let submissions=0;
 if(guest)Object.assign(stage.dataset,{guest:"qa",timed:"true",callState:"active"});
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
 const map={"#dictate-answer":toggle,"#dictation-status":notice,"#answer":answer,"#answer-form button[type=submit]":submit,".call-stage":stage,"#main":guest?main:undefined,"#send-turn":guest?send:undefined,"#answer-form":{requestSubmit(){submissions++;}}};
 const ctx={window,document:{hidden:false,querySelector:k=>map[k]},performance:{now:()=>clock},
  setTimeout:(fn,ms)=>{timers.set(++id,{fn,ms});return id;},clearTimeout:n=>timers.delete(n),
  MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type;}},CustomEvent:class{constructor(type,opts){this.type=type;this.detail=opts.detail;}}};
 vm.runInNewContext(code,ctx);
 return {turns,toggle,notice,answer,submit,stage,send,instances,events,submitted:()=>submissions,hasTimer:ms=>[...timers.values()].some(t=>t.ms===ms),click:()=>toggle.handlers.click(),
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
 h=harness(undefined,true);await h.click();r=h.instances[0];r.onstart();
 h.fire(9000);assert.match(h.notice.textContent,/take your time/i);assert.equal(h.submitted(),0);assert.equal(h.hasTimer(9000),false);
 r.onspeechstart();r.onspeechend();result(r,"I would start by");
 assert.equal(h.stage.dataset.quietWindowMs,"5000");assert.equal(h.hasTimer(3000),false);assert.equal(h.hasTimer(5000),true);
 r.onspeechstart();assert.equal(h.hasTimer(5000),false);
 r.onresult({results:[Object.assign([{transcript:"I would start by"}],{isFinal:true}),Object.assign([{transcript:"checking"}],{isFinal:false})]});r.onspeechend();
 assert.equal(h.hasTimer(3000),false);assert.equal(h.hasTimer(5000),false);
 result(r,"I would start by checking the logs.");assert.equal(h.stage.dataset.quietWindowMs,"3000");h.fire(3000);assert.equal(r.stopped,true);r.onend();assert.equal(h.submitted(),1);assert.equal(h.stage.dataset.quietWindowMs,undefined);
 h=harness(undefined,true);await h.click();r=h.instances[0];r.onstart();result(r,"I would start by");h.send.handlers.click();r.onend();assert.equal(h.submitted(),1);assert.equal(h.hasTimer(5000),false);
 h=harness(undefined,true);await h.click();r=h.instances[0];r.onstart();const staleSpeech=r.onspeechstart;h.suspend();staleSpeech();assert.equal(h.events.filter(e=>e.type==="ic:speech-start").length,0);assert.equal(h.hasTimer(9000),false);
 console.log("GUEST PAUSE QA: one neutral nudge, incomplete clause grace, interim hold, manual and normal auto-submit, suspension PASS");
 console.log("DICTATION FIXTURE QA: availability/start/stop watchdogs, editable text, suspension, stale callbacks, length cap and missing pack PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
