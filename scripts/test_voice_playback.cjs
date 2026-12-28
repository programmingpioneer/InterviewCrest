const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs"),path=require("node:path");
const create=require("../app/static/voice-turns.js");
const code=fs.readFileSync(path.join(__dirname,"../app/static/voice-playback.js"),"utf8");
let voiceList=[{name:"Remote",lang:"en-US",localService:false,voiceURI:"remote"},{name:"Local",lang:"en-GB",localService:true,voiceURI:"local",default:true},{name:"Other",lang:"fr-FR",localService:true,voiceURI:"fr"}];
let timers=new Map(),id=0,spoken=[],cancelled=0,listeners={};
function el(value=""){return {value,disabled:false,readOnly:false,textContent:"",dataset:{},options:[],handlers:{},setAttribute(){},addEventListener(k,f){this.handlers[k]=f},replaceChildren(){this.options=[];this.value=""},add(o){this.options.push(o)}}}
const stage=el(),button=el(),choice=el(),rate=el("0.8"),notice=el(),answer=el(),question=el(),form=el();
question.textContent="Explain your project.";
const turns=create(),synth={getVoices:()=>voiceList,speak:u=>spoken.push(u),cancel:()=>cancelled++,addEventListener(k,f){listeners[k]=f}};
class Utterance{constructor(text){this.text=text;}}
const map={".call-stage":stage,"#read-question":button,"#local-voice":choice,"#voice-rate":rate,"#playback-status":notice,"#answer":answer,"#question-text":question,"#answer-form":form};
vm.runInNewContext(code,{Event,window:{dispatchEvent(e){listeners[e.type]?.(e)},icVoiceTurns:turns,speechSynthesis:synth,SpeechSynthesisUtterance:Utterance,addEventListener(k,f){listeners[k]=f}},document:{hidden:false,querySelector:k=>map[k]},Option:class{constructor(text,value){this.text=text;this.value=value}},MutationObserver:class{observe(){}},setTimeout:(fn,ms)=>{timers.set(++id,{fn,ms});return id},clearTimeout:n=>timers.delete(n)});
function fire(ms){const item=[...timers].find(([,v])=>v.ms===ms);assert.ok(item);timers.delete(item[0]);item[1].fn();}
assert.equal(choice.options.length,1);assert.equal(choice.options[0].text,"Local (en-GB)");
button.handlers.click();assert.equal(spoken[0].voice.voiceURI,"local");assert.equal(spoken[0].rate,.8);assert.equal(turns.acquire("dictation"),null);
fire(8000);assert.equal(cancelled,1);assert.equal(turns.state(),"idle");
button.handlers.click();const old=spoken[1].onend;spoken[1].onstart();assert.equal(stage.dataset.speaking,"true");fire(90000);assert.equal(turns.state(),"idle");
button.handlers.click();old();assert.equal(turns.state(),"playback");spoken[2].onstart();spoken[2].onend();assert.equal(turns.state(),"idle");assert.match(notice.textContent,/Your turn/);
button.handlers.click();form.handlers.submit();assert.equal(turns.state(),"idle");
button.handlers.click();turns.suspend();listeners["ic:voice-suspend"]();turns.resume();assert.equal(turns.state(),"idle");
voiceList=voiceList.filter(v=>!v.localService);listeners.voiceschanged();button.handlers.click();assert.equal(spoken.length,5);assert.match(notice.textContent,/No local/);
console.log("LOCAL PLAYBACK: voice filtering, rate, startup/playback timeout, stale callbacks, submission and suspend PASS");
