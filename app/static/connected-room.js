const form = document.querySelector("#answer-form");
const answer = document.querySelector("#answer");
const button = form.querySelector("button[type=submit]");
const status = document.querySelector("#room-status");
const transcript = document.querySelector("#transcript");
const main=document.querySelector("#main");
const adaptive=main.dataset.engine==="adaptive";
const refresh=document.querySelector("#refresh-question");
const endpoint=(adaptive?"/api/v1/adaptive-interviews/":"/api/v1/interviews/")+main.dataset.session;
let current = null;
async function api(suffix, payload, post=false) {
  const response = await fetch(endpoint+suffix, post ? {method:"POST",headers:{"Content-Type":"application/json"},body:payload===undefined?undefined:JSON.stringify(payload)} : {});
  if (response.status===401) { location.assign("/login"); throw Error("Sign in required"); }
  if (!response.ok) throw Error("Request failed ("+response.status+"). Reload or retry.");
  return response.json();
}
function render(data) {
  transcript.replaceChildren();
  for (const turn of data.turns) {
    const article=document.createElement("article"), label=document.createElement("strong"), content=document.createElement("p");
    article.dataset.speaker=turn.speaker;
    label.textContent=turn.speaker==="candidate"?"You":main.dataset.topic?"AI Assistant":"Interviewer";
    content.textContent=turn.content;
    article.append(label,content); transcript.append(article);
  }
  const count=data.turns.filter(turn=>turn.speaker==="candidate").length;
  const progress=document.querySelector("#question-progress");
  if(progress){progress.value=count;document.querySelector("#question-progress-label").textContent=count+" of 3 answered";}
  const last=data.turns.at(-1);
  current=data.status==="in_progress" && last?.speaker==="ai" ? last.sequence : null;
  answer.disabled=button.disabled=current===null;
  document.querySelector("#question-count").textContent=current===null?"SESSION STATUS":"QUESTION "+(current/2+1)+" / 3";
  document.querySelector("#question-text").textContent=current===null?"Session "+data.status.replaceAll("_"," "):last.content;
  status.textContent=current===null?"Session saved. Open the review to see your answers.":"Submitted answers are saved.";
  document.querySelector("#review-link")?.remove();
  const waiting=adaptive&&["created","in_progress"].includes(data.status)&&current===null;
  if(refresh)refresh.hidden=!waiting;
  if(waiting){
    const messages={queued:"Question queued. Local worker must process this request.",running:"Question generation in progress.",ready:"Question saved; publication pending.",failed:"Question generation failed. Your submitted answers remain saved.",uncertain:"Generation outcome unknown. Your submitted answers remain saved; no automatic retry.",unavailable:"Question unavailable. Your submitted answers remain saved."};
    document.querySelector("#question-count").textContent="QUESTION STATUS";
    document.querySelector("#question-text").textContent=["failed","uncertain","unavailable"].includes(data.question_state)?"Question unavailable":"Waiting for next question";
    status.textContent=messages[data.question_state]||messages.unavailable;
  }
  main.dataset.sessionStatus=data.status;
  main.dataset.questionState=waiting?(data.question_state||"unavailable"):"";
  window.dispatchEvent(new Event("ic:room-state"));
  if(current===null&&!waiting){const link=document.createElement("a");link.id="review-link";link.className="button";link.href=(main.dataset.topic?"/topic-interview/reports/":main.dataset.roleId?"/role-interview/reports/":"/interview/results/")+main.dataset.session;link.textContent=document.querySelector("#main").dataset.topic?"View Topic Report":document.querySelector("#main").dataset.roleId?"View Role Report":"View interview review";status.after(link);}
}
async function load() {
  try {
    let data=await api("/turns");
    if(!adaptive&&data.status==="created") data=await api("/start",undefined,true);
    render(data);
  } catch(error) { status.textContent=error.message; if(refresh)refresh.hidden=false; }
}
form.addEventListener("submit",async event=>{
  event.preventDefault();
  if(button.disabled||current===null||!answer.value.trim())return;
  button.disabled=true;
  answer.readOnly=true;
  main.dataset.saving="true";window.dispatchEvent(new Event("ic:room-state"));
  try {
    const data=await api("/answers",{sequence:current,answer:answer.value.trim()},true);
    answer.value=""; render(data); window.dispatchEvent(new Event("ic:answer-saved"));
  } catch(error) { status.textContent=error.message; }
  finally { answer.readOnly=false; button.disabled=current===null; main.dataset.saving="false";window.dispatchEvent(new Event("ic:room-state")); }
});
if(refresh)refresh.addEventListener("click",async()=>{refresh.disabled=true;try{await load();}finally{refresh.disabled=false;}});
load();
