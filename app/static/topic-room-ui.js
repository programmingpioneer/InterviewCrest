
(() => {
 "use strict";
 const main=document.getElementById("main");
 if(!main?.dataset.topic)return;
 const get=(id)=>document.getElementById(id);
 const stage=get("voice-controls"),question=get("question-text"),answer=get("answer");
 const show=(id)=>{const el=get(id);el.hidden=false;return el;};
 const hint=show("topic-hint"),hintText=get("topic-hint-text");
 const caption=show("topic-caption-toggle"),captionPanel=get("topic-live-captions"),captionText=get("topic-caption-text");
 main.classList.add("topic-reference-room");
 const make=(tag,cls,text)=>{
  const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;
 };
 const stageGraphic=stage.querySelector(".topic-assistant-display");
 stageGraphic.hidden=true;
 const participants=stage.querySelector(".studio-participants");
 const portrait=participants.querySelector(".interviewer-tile");
 const portraitLabel=portrait.querySelector(".ic-participant-name");
 portraitLabel.querySelector("strong").textContent="Alex Mercer · AI Assistant";
 portraitLabel.querySelector("p").textContent="Scripted questions · Local voice";
 const footer=make("div","topic-ref-portrait-footer");
 const live=make("div","topic-ref-listening");
 const orb=make("span","topic-ref-voice-orb");
 orb.setAttribute("aria-hidden","true");
 live.append(orb,get("studio-state"));
 footer.append(portraitLabel,live);portrait.append(footer);

 const cam=make("div","topic-ref-camera");
 const camFoot=make("div","topic-ref-camera-footer");
 const micState=make("span","topic-ref-mic-state","Mic off");
 camFoot.append(make("strong","","You"),micState);
 cam.append(participants.querySelector(".ic-camera-off"),get("camera-frame"),camFoot);
 participants.append(cam);

 const topbar=document.querySelector(".studio-topbar .nav");
 const badge=make("span","topic-ref-header-icon");
 badge.innerHTML='<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 19v3M5 10v2a7 7 0 0 0 14 0v-2"/><rect x="9" y="2" width="6" height="13" rx="3"/></svg>';
 const context=topbar.querySelector(".studio-context");
 context.before(badge);
 const identity=make("div","topic-ref-identity");
 topbar.prepend(identity);identity.append(badge,context);
 const timerBar=make("div","topic-ref-timer");
 const progress=make("span","topic-ref-session-progress");
 timerBar.append(get("timer"),progress);
 const actions=topbar.querySelector(".studio-session-meta");
 actions.before(timerBar);
 const leave=get("leave-studio");
 leave.textContent="Leave room";
 leave.href="/topic-interview?topic="+main.dataset.topic;
 actions.append(leave);

 const feedback=make("div","topic-ref-response-tools");
 const status=get("room-status");
 const existingReview=get("review-link");
 feedback.append(status);
 const refresh=get("refresh-question");
 if(refresh)status.before(refresh);
 if(existingReview)status.after(existingReview);
 stage.append(feedback);
 stage.parentElement.querySelector(".practice-panel").hidden=true;
 const updateStatus=()=>{
  status.classList.toggle("sr-only",status.textContent==="Submitted answers are saved.");
 };
 new MutationObserver(updateStatus).observe(status,{childList:true,characterData:true,subtree:true});
 updateStatus();

 const panel=stage.querySelector(".room-control-panel");
 const toolbar=make("div","topic-ref-toolbar");
 panel.prepend(toolbar);
 for(const id of ["mute","camera-toggle","topic-caption-toggle","call-start","send-turn"]) toolbar.append(get(id));
 panel.querySelector(".turn-actions")?.remove();
 panel.querySelector(".call-controls")?.remove();
 get("send-turn").textContent="Submit & next";
 const captionRail=stage.parentElement.querySelector(".studio-transcript");
 const captionTitle=get("transcript-heading");
 captionTitle.textContent="Live transcript";
 captionRail.querySelector(".studio-panel-heading .eyebrow").hidden=true;
 get("transcript").before(captionPanel);
 captionPanel.hidden=false;
 caption.setAttribute("aria-pressed","true");
 const retryMic=make("button","button secondary","Retry microphone");
 retryMic.type="button";retryMic.hidden=true;
 get("dictation-status").after(retryMic);
 retryMic.addEventListener("click",()=>get("dictate-answer").click());
 let liveCaption="";
 window.addEventListener("ic:live-caption",event=>{liveCaption=event.detail;update();});
 window.addEventListener("ic:answer-saved",()=>{liveCaption="";update();});

 const toolsRail=make("div","topic-ref-rail");
 captionRail.before(toolsRail);toolsRail.append(captionRail);
 const scratch=make("section","auth-card room-panel topic-ref-scratchpad");
 const scratchLabel=make("label","","Scratchpad (not scored)");
 scratchLabel.htmlFor="topic-scratchpad";
 const notes=make("textarea","");notes.id="topic-scratchpad";notes.rows=4;notes.maxLength=4000;
 notes.placeholder="Private notes for this page…";
 notes.setAttribute("aria-describedby","topic-scratchpad-help");
 const scratchHelp=make("p","note","Only on this page. Not submitted or saved.");
 scratchHelp.id="topic-scratchpad-help";
 scratch.append(scratchLabel,notes,scratchHelp);
 toolsRail.append(scratch);
 let currentQuestion="";
 function closeHint(){
  hint.setAttribute("aria-expanded","false");hintText.hidden=true;
 }
 function update(){
  hint.disabled=answer.disabled;
  const count=get("question-progress").value;
  progress.textContent=count+" / 3 answered";
  const hasMic=stage.dataset.listening==="true"&&stage.dataset.muted!=="true";
  micState.textContent=hasMic?"Mic on":stage.dataset.muted==="true"?"Muted":"Mic off";
  const title=question.textContent.trim();
  if(title!==currentQuestion){
   currentQuestion=title;closeHint();
   const note=get("topic-action-note");note.hidden=true;
  }
  const voice=stage.dataset.dictationState||"idle";
  retryMic.hidden=answer.disabled||get("dictate-answer").disabled||voice!=="idle"||stage.dataset.callState!=="active"||stage.dataset.speaking==="true"||stage.dataset.muted==="true";
  if(!captionPanel.hidden){
   const draft=liveCaption||answer.value.trim();
   captionText.textContent=draft||"Speak after the question. Your words will appear here.";
  }
 }
 hint.addEventListener("click",()=>{
  if(answer.disabled)return;
  if(!hintText.hidden){closeHint();return;}
  const n=Number(get("question-progress").value);
  const cues=[
   "Start with a definition in your own words, then explain why it matters.",
   "Walk through a concrete example. Explain your choice and what you would check.",
   "Name a common mistake, explain its consequence, then describe a better approach."
  ];
  hintText.textContent=cues[Math.min(n,cues.length-1)];
  hintText.hidden=false;hint.setAttribute("aria-expanded","true");
 });
 caption.addEventListener("click",()=>{
  captionPanel.hidden=!captionPanel.hidden;
  caption.setAttribute("aria-pressed",String(!captionPanel.hidden));
  update();
 });
 answer.addEventListener("input",update);
 window.addEventListener("ic:room-state",update);
 new MutationObserver(update).observe(stage,{attributes:true,attributeFilter:["data-dictation-state","data-call-state","data-muted","data-listening","data-speaking"]});
 update();
})();
