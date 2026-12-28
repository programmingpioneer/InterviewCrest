(() => {
 const main=document.querySelector("#main"),stage=document.querySelector(".call-stage"), state=document.querySelector("#studio-state"), answer=document.querySelector("#answer"), count=document.querySelector("#answer-length");
 if(!stage||!state||!answer||!count)return;
 // Keep voice practice primary while preserving the real form and its listeners.
 if(main.dataset.roleId){
  const form=answer.form;
  if(form&&!form.closest("details")){
   const fallback=document.createElement("details"),title=document.createElement("summary");
   fallback.className="studio-device-settings";
   title.textContent="Type instead";
   form.before(fallback);
   fallback.append(title,form);
  }
 }
 function update(){
  const q=main.dataset.questionState;
  const label=stage.dataset.callState==="completed"?"Submitted":stage.dataset.callState==="paused"?"Call paused":main.dataset.saving==="true"?"Saving answer":stage.dataset.dictationState==="stopping"?"Finishing transcript":stage.dataset.listening==="true"?"Listening":stage.dataset.speaking==="true"?"Speaking":stage.dataset.dictationState==="checking"||stage.dataset.dictationState==="starting"?"Preparing microphone":stage.dataset.playbackState==="starting"?"Preparing voice":["failed","uncertain","unavailable"].includes(q)?"Question unavailable":q?"Waiting for question":answer.disabled?"No active question":stage.dataset.callState==="active"?"Your turn":"Ready";
  if(state.textContent!==label)state.textContent=label;
  count.textContent=answer.value.length+" / 4000";
 }
 new MutationObserver(update).observe(stage,{attributes:true,attributeFilter:["data-listening","data-speaking","data-call-state","data-dictation-state","data-playback-state"]});
 new MutationObserver(update).observe(answer,{attributes:true,attributeFilter:["disabled"]});
 answer.addEventListener("input",update);window.addEventListener("ic:dictation-complete",update);
 window.addEventListener("ic:answer-saved",update);window.addEventListener("ic:room-state",update);update();
})();
