(() => {
 "use strict";
 function measure(text,elapsedMs){
  if(typeof text!=="string"||text.length>4000||!Number.isFinite(elapsedMs)||elapsedMs<=0||elapsedMs>120000)return null;
  const words=text.match(/[\p{L}\p{N}]+(?:['\u2019][\p{L}\p{N}]+)*/gu)||[];
  if(!words.length)return null;
  const fillers=words.filter(word=>/^(um+|uh+|erm+|hmm+)$/i.test(word)).length;
  return {words:words.length,seconds:Math.round(elapsedMs/100)/10,
   pace:elapsedMs>=5000&&words.length>=5?Math.round(words.length*60000/elapsedMs):null,
   fillers};
 }
 function advice(result){
  return {
   pace:result.pace===null?"A longer sample (at least five seconds and five recognized words) is needed for a pace estimate.":"Read the transcript aloud at a comfortable pace. Pause between main points and check that each point is clear.",
   fillers:result.fillers>0?"Review the recognized filler words. Try a short pause before your next point instead.":"No matching fillers were recognized. Recognition can omit fillers, so this does not prove filler-free speech."
  };
 }
 if(typeof module!=="undefined"&&module.exports){module.exports=measure;module.exports.advice=advice;return;}
 const panel=document.querySelector("#speech-coaching");
 if(!panel)return;
 const answer=document.querySelector("#answer"),stage=document.querySelector(".call-stage");
 const ids=["speech-words","speech-seconds","speech-pace","speech-fillers","speech-coaching-status","speech-filler-advice"];
 let snapshot=null;
 function reset(){
  snapshot=null;panel.hidden=true;
  for(const id of ids)document.getElementById(id).textContent="";
  document.querySelector("#speech-edited").hidden=true;
 }
 window.addEventListener("ic:dictation-complete",event=>{
  reset();
  const result=measure(event.detail?.text,event.detail?.elapsedMs);
  if(!result)return;
  snapshot=answer.value;
  const tips=advice(result);
  document.querySelector("#speech-words").textContent=String(result.words);
  document.querySelector("#speech-seconds").textContent=result.seconds+" s";
  document.querySelector("#speech-pace").textContent=result.pace===null?"Not enough data":result.pace+" wpm";
  document.querySelector("#speech-fillers").textContent=String(result.fillers);
  document.querySelector("#speech-coaching-status").textContent=tips.pace;
  document.querySelector("#speech-filler-advice").textContent=tips.fillers;
  panel.hidden=false;
 });
 answer.addEventListener("input",()=>{if(snapshot!==null)document.querySelector("#speech-edited").hidden=answer.value===snapshot;});
 new MutationObserver(()=>{if(["checking","starting"].includes(stage.dataset.dictationState))reset();}).observe(stage,{attributes:true,attributeFilter:["data-dictation-state"]});
 document.querySelector("#dismiss-speech-coaching").addEventListener("click",()=>{reset();answer.focus();});
 window.addEventListener("ic:answer-saved",reset);
 new MutationObserver(()=>{if(answer.disabled)reset();}).observe(answer,{attributes:true,attributeFilter:["disabled"]});
 window.addEventListener("pagehide",reset);
})();
