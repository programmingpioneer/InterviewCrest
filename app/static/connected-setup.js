const setup = document.querySelector("#setup-form");
const topic=setup.dataset.topic;
const domain={"web-development":"frontend","data-science-ai":"data-analyst","behavioral":"general-hr","hr-general":"general-hr"};
const start = document.querySelector("button[form=setup-form]");
const notice = document.querySelector("#setup-status");
const startLabel = start.textContent;
const roleCards = document.querySelector("#role-cards");
const summary = document.querySelector("#setup-selection");
const signIn = topic ? "/login?topic="+encodeURIComponent(topic) : "/login?view=role";
let pending = null;
let selected = null;
let preparation=null;
function updatePreparation(category){
 if(topic)return;
 const panel=document.querySelector("#role-preparation");if(!panel)return;
 const items=panel.querySelector("[data-role-prep-items]");
 const title=panel.querySelector("[data-role-prep-title]");
 title.textContent="Prepare for "+category.name;
 items.replaceChildren();
 const available=preparation?.roles?.[category.slug]||preparation?.fallback||[];
 const skills=Array.isArray(category.skills)?category.skills:[];
 for(const [i,skill] of skills.entries()){
  const detail=available.find(x=>x.title===skill)||available[i];
  const card=document.createElement("article");card.className="role-prep-card";
  const index=document.createElement("span");index.className="role-prep-number";index.textContent=String(i+1).padStart(2,"0");
  const copy=document.createElement("div"),heading=document.createElement("strong");heading.textContent=skill;copy.append(heading);
  if(detail&&detail.title===skill&&typeof detail.summary==="string"){
   const description=document.createElement("p");description.textContent=detail.summary;copy.append(description);
   if(/^[a-z0-9-]+\/[a-z0-9-]+$/.test(detail.key)){
    const a=document.createElement("a");a.href="/v2-static/public-guides/"+detail.key+".html";a.target="_blank";a.rel="noopener noreferrer";a.textContent="Review skill guide ↗";a.className="role-prep-link";copy.append(a);
   }
  }
  card.append(index,copy);items.append(card);
 }
 panel.hidden=false;
 const u=new URL(location.href);u.searchParams.set("role",String(category.id));history.replaceState(history.state,"",u.href);
}

function selectRole(category) {
  selected = category;
  summary.hidden = false;
  summary.textContent = "Selected role: "+category.name+" · "+category.skills.join(", ");
  notice.textContent = "";
  start.disabled = false;
  updatePreparation(category);
}
async function loadCategories() {
  try {
    const response = await fetch("/api/v1/interviews/categories");
    if (response.status === 401) { location.assign(signIn); return; }
    if (!response.ok) throw Error();
    const categories = await response.json();
    if (!categories.length) { notice.textContent = "No interview categories configured."; return; }
    if (topic) {
      selected = categories.find(c=>c.slug===(domain[topic.split("/")[0]]||"software-engineering")) || categories[0];
      start.disabled = false;
      notice.textContent = "";
      return;
    }
    try{
      const r=await fetch("/v2-static/role-preparation.json",{credentials:"same-origin",cache:"no-store"});
      if(r.ok)preparation=await r.json();
    }catch{}
    for (const category of categories) {
      const card=document.createElement("label");
      card.className="role-card";
      const radio=document.createElement("input");
      radio.type="radio";radio.name="role";radio.value=String(category.id);
      radio.addEventListener("change",()=>selectRole(category));
      const title=document.createElement("strong");
      title.textContent=category.name;
      const skills=document.createElement("span");
      skills.textContent=category.skills.join(" · ");
      card.append(radio,title,skills);
      roleCards.append(card);
    }
    notice.textContent = "Choose a role to view its preparation topics first.";
    const requestedLevel = new URLSearchParams(location.search).get("level");
    for (const option of setup.querySelectorAll('input[name="level"]')) {
      if (option.value === requestedLevel) option.checked = true;
    }
    const requestedRole = new URLSearchParams(location.search).get("role");
    const previous = categories.find(category => String(category.id) === requestedRole);
    if (previous) {
      roleCards.querySelector(`input[value="${previous.id}"]`).checked = true;
      selectRole(previous);
    } else if (categories.length === 1) {
      roleCards.querySelector("input").checked=true;
      selectRole(categories[0]);
    }
  } catch { notice.textContent = "Unable to load practice options. Reload to retry."; }
}
setup.addEventListener("submit", async event => {
  event.preventDefault();
  if (start.disabled || !selected) return;
  const payload = {category_id:selected.id,level:setup.elements.level.value,language:"en"};
  if(topic)payload.topic=topic;
  else payload.practice='role';
  const endpoint="/api/v1/interviews";
  const body=JSON.stringify(payload);
  const fingerprint=endpoint+":"+body;
  if (!pending || pending.fingerprint !== fingerprint) pending = {fingerprint,key:crypto.randomUUID()};
  start.disabled = true;
  const controls=Array.from(setup.querySelectorAll("select, input[type=radio]"));
  controls.forEach(control=>control.disabled=true);
  notice.textContent="Creating your practice session...";
  start.textContent="Starting practice...";
  try {
    const response = await fetch(endpoint, {method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:body});
    if (response.status === 401) { location.assign(signIn); return; }
    if (!response.ok) { notice.textContent = response.status === 429 ? "Practice limit reached. Try later." : "Unable to create session. Retry with the same selections."; return; }
    const session = await response.json();
    if (session.id) {
      try { sessionStorage.setItem("ic:call",String(session.id)); } catch {}
    }
    location.assign((topic?"/topic-interview/room/":"/role-interview/room/")+session.id);
    pending = null;
    start.textContent = "Session saved";
    return;
  } catch { notice.textContent = "Connection unavailable. Retry with the same selections."; }
  finally { if (pending) { start.disabled=false; start.textContent=startLabel; controls.forEach(control=>control.disabled=false); } }
});
loadCategories();
const recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
const readiness=document.querySelector("#voice-ready");
const mode=setup.elements.mode, install=document.querySelector("#install-pack");


async function checkVoice(){
  let result="unavailable";
  try {
    result=await recognition.available({langs:["en-US"],processLocally:true});
  } catch {}
  const ready=result==="available";
  install.hidden=result!=="downloadable"||typeof recognition?.install!=="function";
  mode.value=ready?"handsfree":"fallback";
  mode.dispatchEvent(new Event("change",{bubbles:true}));
  readiness.textContent=ready?"English voice input available on this device.":
    (topic?"Local English recognition unavailable. Enable the English speech pack or use a supported browser.":"Local English recognition unavailable. Text answers are available.");
}
install.addEventListener("click",async()=>{
  install.disabled=true;
  readiness.textContent="Downloading English speech support...";
  try {
    await recognition.install({langs:["en-US"],processLocally:true});
    await checkVoice();
  } catch {readiness.textContent="Download unavailable. Continue with text or try again.";}
  finally {install.disabled=false;}
});
const audioSettings=document.querySelector("#setup-audio-settings");
const audioVoice=document.querySelector("#setup-local-voice");
const audioRate=document.querySelector("#setup-voice-rate");
const setupSynth=window.speechSynthesis;
function localSetupVoices(){
  try{return setupSynth?.getVoices().filter(v=>v.localService===true&&/^en(?:[-_]|$)/i.test(v.lang))??[];}
  catch{return [];}
}
let preferredVoice="",preferredRate="1";
function saveAudioSettings(){
  preferredVoice=audioVoice.value;
  preferredRate=audioRate.value;
  try{sessionStorage.setItem("ic:topic-audio",JSON.stringify({voice:preferredVoice,rate:preferredRate}));}
  catch{}
}
if(topic&&audioSettings){
  audioSettings.hidden=false;
  try{
    const prefs=JSON.parse(sessionStorage.getItem("ic:topic-audio")||"null");
    if(typeof prefs?.voice==="string")preferredVoice=prefs.voice;
    if(["0.8","1","1.15"].includes(prefs?.rate))preferredRate=prefs.rate;
  }catch{}
  audioRate.value=preferredRate;
  function listSetupVoices(){
    const voices=localSetupVoices();
    audioVoice.replaceChildren();
    for(const voice of voices)audioVoice.add(new Option(voice.name+" ("+voice.lang+")",voice.voiceURI));
    if(!voices.length)audioVoice.add(new Option("No local English voice",""));
    const chosen=voices.find(v=>v.voiceURI===preferredVoice)??voices.find(v=>v.default)??voices[0];
    if(chosen)audioVoice.value=chosen.voiceURI;
    audioVoice.disabled=audioRate.disabled=!voices.length||!window.SpeechSynthesisUtterance;
  }
  listSetupVoices();
  setupSynth?.addEventListener?.("voiceschanged",listSetupVoices);
  audioVoice.addEventListener("change",saveAudioSettings);
  audioRate.addEventListener("change",saveAudioSettings);
}
const speaker=document.querySelector("#check-speaker");
speaker.addEventListener("click",()=>{
  const out=document.querySelector("#speaker-result");
  const voices=localSetupVoices();
  const voice=topic?(voices.find(v=>v.voiceURI===audioVoice?.value)??voices.find(v=>v.default)??voices[0]):voices[0];
  if(!voice){out.textContent="No local English voice found. Questions will appear on screen.";return;}
  const sample=new SpeechSynthesisUtterance("Welcome to your interview. Can you hear me clearly?");
  sample.voice=voice;
  if(topic)sample.rate=Number(preferredRate);
  sample.onend=()=>out.textContent="Sample finished. Adjust your device volume if needed.";
  sample.onerror=()=>out.textContent="Playback unavailable. Questions will appear on screen.";
  speechSynthesis.cancel();
  speechSynthesis.speak(sample);
});
setup.addEventListener("submit",()=>window.speechSynthesis?.cancel());
checkVoice();
