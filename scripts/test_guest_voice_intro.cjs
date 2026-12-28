const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path");
const create=require("../app/static/voice-turns.js");
const code=fs.readFileSync(path.join(__dirname,"../app/static/voice-playback.js"),"utf8");
function el(value=""){return{value,disabled:false,readOnly:false,textContent:"",dataset:{},options:[],handlers:{},setAttribute(){},addEventListener(k,f){this.handlers[k]=f},replaceChildren(){this.options=[];this.value=""},add(o){this.options.push(o)}}}
const stage=el(),button=el(),choice=el(),rate=el("1"),notice=el(),answer=el(),question=el(),form=el(),room=el(),progress=el("0");
room.dataset={guest:"yes",timed:"true",leadIn:"Hi. Let's get started."};question.textContent="Explain your approach.";
const turns=create(),spoken=[],timers=new Map();let id=0,observer;
const synth={getVoices:()=>[{name:"Local",lang:"en-US",localService:true,voiceURI:"local",default:true}],speak:u=>spoken.push(u),cancel(){},addEventListener(){}};
class Utterance{constructor(text){this.text=text;}}
const map={".call-stage":stage,"#read-question":button,"#local-voice":choice,"#voice-rate":rate,"#playback-status":notice,"#answer":answer,"#question-text":question,"#answer-form":form,"#main":room,"#guest-progress":progress};
vm.runInNewContext(code,{Event,window:{dispatchEvent(){},icVoiceTurns:turns,speechSynthesis:synth,SpeechSynthesisUtterance:Utterance,addEventListener(){}},document:{hidden:false,querySelector:k=>map[k]},Option:class{constructor(text,value){this.text=text;this.value=value}},MutationObserver:class{constructor(fn){observer=fn}observe(){}},sessionStorage:{getItem(){return null}},setTimeout:(fn,ms)=>{timers.set(++id,{fn,ms});return id},clearTimeout:n=>timers.delete(n)});
button.handlers.click();assert.equal(spoken[0].text,"Hi. Let's get started. Explain your approach.");
spoken[0].onstart();observer();assert.equal(turns.state(),"playback");spoken[0].onend();
button.handlers.click();assert.equal(spoken[1].text,"Explain your approach.");spoken[1].onstart();spoken[1].onend();
progress.value="1";room.dataset.leadIn="Let's build on that.";question.textContent="How would you test it?";
button.handlers.click();assert.equal(spoken[2].text,"Let's build on that. How would you test it?");
spoken[2].onstart();observer();assert.equal(turns.state(),"playback");spoken[2].onend();
console.log("GUEST TRANSITIONS: first playback includes neutral lead-in, repeat omits it, new turn preserves lease.");
