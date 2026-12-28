(() => {
 const start = (signal) => {

"use strict";
const reader=document.querySelector("#topic-reader");
if(!reader)return;
const category=reader.dataset.category,topic=reader.dataset.topic;
const difficulty=document.querySelector("#question-difficulty"),refresh=document.querySelector("#refresh-questions");
const status=document.querySelector("#reader-status"),list=document.querySelector("#question-list");
const pagination=document.querySelector("#reader-pagination"),previous=document.querySelector("#previous-questions"),next=document.querySelector("#next-questions"),page=document.querySelector("#reader-page");
const levels={beginner:"Beginner",intermediate:"Intermediate",advanced:"Advanced"};
const origins={original_practice:"Original practice",reported_experience:"Reported candidate experience",official_sample:"Official sample",ai_assisted_practice:"AI-assisted practice"};
const kinds={official_technical:"Technical reference",official_admission:"Admission guidance",public_employer:"Employer guidance",candidate_report:"Candidate report",behavioral_framework:"Behavioral framework",reviewed_scenario:"Reviewed scenario"};
let cursors=[0],index=0,nextCursor=null,request=null,serial=0;
function el(tag,text,className){
 const node=document.createElement(tag);
 if(text!==undefined)node.textContent=text;
 if(className)node.className=className;
 return node;
}
function validText(value,max){return typeof value==="string"&&value.trim().length>0&&value.length<=max;}
function has(map,key){return typeof key==="string"&&Object.hasOwn(map,key);}
function safeLink(raw){
 if(!validText(raw,2048)||/[\\\s]/u.test(raw))throw Error("Invalid source URL");
 const url=new URL(raw);
 if(url.protocol!=="https:"||url.username||url.password||url.port||!url.hostname)throw Error("Invalid source URL");
 return url.href;
}
function dateLabel(value){
 if(typeof value!=="string"||!/^\d{4}-\d{2}-\d{2}T/.test(value))throw Error("Invalid review date");
 const date=new Date(value.endsWith("Z")||/[+-]\d{2}:\d{2}$/.test(value)?value:value+"Z");
 if(!Number.isFinite(date.valueOf()))throw Error("Invalid review date");
 return new Intl.DateTimeFormat("en",{year:"numeric",month:"short",day:"numeric",timeZone:"UTC"}).format(date);
}
function section(parent,title,content){
 const block=el("section",undefined,"answer-section");
 block.append(el("h4",title),el("p",content,"answer-copy"));parent.append(block);
}
function card(item){
 if(!item||!Number.isSafeInteger(item.id)||item.id<=0||!Number.isSafeInteger(item.version)||item.version<=0||!has(levels,item.difficulty)||!has(origins,item.origin))throw Error("Invalid question");
 for(const [key,max] of Object.entries({prompt:1000,sample_answer:4000,explanation:4000,example:4000,follow_up:1000,common_mistake:2000}))if(!validText(item[key],max))throw Error("Invalid question text");
 if(!Array.isArray(item.sources)||item.sources.length<1||item.sources.length>5)throw Error("Invalid sources");
 const article=el("article",undefined,"reader-question");
 const meta=el("div",undefined,"question-meta");
 meta.append(el("span",levels[item.difficulty],"question-level"),el("span",origins[item.origin],"question-origin"));
 article.append(meta,el("h3",item.prompt));
 if(item.origin==="reported_experience")article.append(el("p","A publicly reported experience, not a guaranteed interview question.","note"));
 const answer=el("details",undefined,"question-answer");
 const summary=el("summary","Show sample answer");answer.append(summary);
 answer.addEventListener("toggle",()=>{summary.textContent=answer.open?"Hide sample answer":"Show sample answer";});
 const content=el("div",undefined,"answer-content");
 section(content,"Sample answer",item.sample_answer);section(content,"Detailed explanation",item.explanation);
 section(content,"Practical example",item.example);section(content,"Follow-up question",item.follow_up);section(content,"Common mistake",item.common_mistake);
 answer.append(content);article.append(answer);
 const sources=el("details",undefined,"question-sources");sources.append(el("summary","Source references ("+item.sources.length+")"));
 const ul=el("ul");
 for(const source of item.sources){
  if(!source||!has(kinds,source.kind)||!validText(source.title,250)||!validText(source.attribution,500)||!validText(source.evidence_note,2000))throw Error("Invalid source");
  const li=el("li");const a=el("a",source.title);a.href=safeLink(source.url);a.target="_blank";a.rel="noopener noreferrer";a.referrerPolicy="no-referrer";
  li.append(el("span",kinds[source.kind],"source-kind"),a,el("p",source.attribution,"note"),el("p",source.evidence_note,"source-evidence"));ul.append(li);
 }
 sources.append(ul);article.append(sources,el("p","Revision "+item.version+" ? Reviewed "+dateLabel(item.reviewed_at)+" (UTC)","question-reviewed"));
 return article;
}
function controls(busy){
 difficulty.disabled=false;refresh.disabled=busy;previous.disabled=busy||index===0;next.disabled=busy||nextCursor===null;
 pagination.hidden=busy||(index===0&&nextCursor===null);page.textContent="Page "+(index+1);list.setAttribute("aria-busy",String(busy));
}
async function load(){
 const token=++serial;request?.abort();const controller=new AbortController();request=controller;
 nextCursor=null;list.replaceChildren();status.textContent="Loading reviewed questions...";controls(true);
 const params=new URLSearchParams({limit:"5",after:String(cursors[index])});
 if(difficulty.value)params.set("difficulty",difficulty.value);
 const timeout=setTimeout(()=>controller.abort(),12000);
 try{
  const response=await fetch("/api/v1/learning-hub/categories/"+encodeURIComponent(category)+"/topics/"+encodeURIComponent(topic)+"/questions?"+params,{credentials:"same-origin",cache:"no-store",signal:controller.signal});
  if(!response.ok)throw Error("Unavailable");
  const data=await response.json();
  if(token!==serial)return;
  if(data.category!==category||data.topic!==topic||!["available","unmapped"].includes(data.status)||!Array.isArray(data.items)||data.items.length>5)throw Error("Invalid response");
  if(data.status==="unmapped"&&(data.items.length||data.next_after!==null))throw Error("Invalid mapping");
  let last=cursors[index];
  const fragment=document.createDocumentFragment();
  for(const item of data.items){
   if(!Number.isSafeInteger(item.id)||item.id<=last||(difficulty.value&&item.difficulty!==difficulty.value))throw Error("Invalid page");
   last=item.id;fragment.append(card(item));
  }
  if(data.next_after!==null&&(!data.items.length||data.next_after!==last||last<=cursors[index]))throw Error("Invalid cursor");
  if (reader.closest(".guide-view") && !index && !difficulty.value) {
   reader.hidden = !data.items.length;
  }
  list.replaceChildren(fragment);nextCursor=data.next_after;
  if(data.items.length)list.dispatchEvent(new CustomEvent("questionsready",{detail:data.items}));
  status.textContent=data.status==="unmapped"?"Reviewed questions have not been connected to this topic yet.":data.items.length===0?(index?"No further published questions. Return to the previous page or refresh.":difficulty.value?"No published questions at this difficulty. Try another level.":"No reviewed questions published for this topic yet."):data.items.length+" published question"+(data.items.length===1?"":"s")+" on this page.";
 }catch{
  if(token!==serial)return;
  list.replaceChildren();status.textContent="Reviewed questions could not be loaded. Refresh questions to try again.";
 }finally{
  clearTimeout(timeout);if(token===serial){request=null;controls(false);}
 }
}
difficulty.addEventListener("change",()=>{cursors=[0];index=0;load();});
refresh.addEventListener("click",()=>{cursors=[0];index=0;load();});
previous.addEventListener("click",()=>{if(index>0){index--;cursors=cursors.slice(0,index+1);load();}});
next.addEventListener("click",()=>{if(nextCursor!==null){cursors=cursors.slice(0,index+1);cursors.push(nextCursor);index++;load();}});
window.addEventListener("pagehide",()=>{serial++;request?.abort();},{signal});
 signal.addEventListener("abort",()=>{serial++;request?.abort();},{once:true});
window.addEventListener("pageshow",event=>{if(event.persisted){cursors=[0];index=0;load();}},{signal});
load();

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/learning-reader.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
