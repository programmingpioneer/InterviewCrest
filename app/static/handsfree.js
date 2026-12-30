(() => {
 const get = id => document.getElementById(id);
 const stage = document.querySelector(".call-stage");
 const start = get("call-start"), answer = get("answer"), main = get("main");
 if (main.dataset.topic || main.dataset.roleId) {
   // Recognition feedback must remain visible when the typing fallback is closed.
   get("call-status").after(get("dictation-status"));
 }
 const active = () => stage.dataset.callState === "active" && !document.hidden &&
     stage.dataset.timedExpired!=="true" && main.dataset.recovering!=="true" && !window.ICCloudVoice?.hasUnsent?.() && !answer.disabled && !answer.readOnly && !answer.value.trim() && main.dataset.saving !== "true";
 const video = get("camera-preview");
 new MutationObserver(()=>get("camera-frame").hidden=video.hidden).observe(video,{attributes:true,attributeFilter:["hidden"]});
 function listen(){
   if (!active()) return;
   if(stage.dataset.muted==="true")return;
   const mic = get("dictate-answer");
   if (!mic.disabled) mic.click();
   else if(main.dataset.timed==="true")get("call-status").textContent="Microphone unavailable. Check permission or retry.";
   else if(!main.dataset.topic)get("call-status").textContent="Local dictation unavailable. Type your answer below.";
 }
 function ask(){
   if (!active()) return;
   if(get("read-question").disabled&&main.dataset.timed==="true"){listen();return;}
   get("read-question").click();
   if (!main.dataset.guest && window.icVoiceTurns.state()==="idle") listen();
 }
 window.addEventListener("ic:spoken",listen);
 window.addEventListener("ic:playback-failed",listen);
 if(main.dataset.timed==="true")window.addEventListener("ic:call-active",ask);else start.addEventListener("click",ask);
 window.addEventListener("ic:answer-saved",()=>setTimeout(ask,0));
 function begin(){
   if (answer.disabled || document.hidden) return;
   try {
     if (sessionStorage.getItem("ic:call") !== main.dataset.session) return;
     sessionStorage.removeItem("ic:call");
     start.click();
   } catch {}
 }
 window.addEventListener("ic:room-state",begin);
 begin();
})();
