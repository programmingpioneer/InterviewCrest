(() => {
 const start = (signal) => {

 "use strict";
 const view=document.querySelector(".topic-workspace.category-browse");
 const curriculum=view?.querySelector(".curriculum");
 if(!curriculum)return;
 const search=curriculum.querySelector("#topic-search");
 const empty=curriculum.querySelector("#topic-search-empty");
 const cards=[...curriculum.querySelectorAll(".curriculum-card")];
 if(!search||!empty||!cards.length)return;
 const sprite="/v2-static/study-icons.svg#";
 const svg=(name)=>{
  const e=document.createElementNS("http://www.w3.org/2000/svg","svg");
  for(const [k,v] of Object.entries({"aria-hidden":"true",focusable:"false",width:"18",height:"18",viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":"2","stroke-linecap":"round","stroke-linejoin":"round"}))e.setAttribute(k,v);
  const u=document.createElementNS("http://www.w3.org/2000/svg","use");u.setAttribute("href",sprite+name);e.append(u);return e;
 };
 const add=(name,cls,text)=>{
  const e=document.createElement(name);if(cls)e.className=cls;if(text)e.textContent=text;return e;
 };
 const category=view.querySelector(".hub-category-hero h1")?.textContent.trim()||"this track";
 const mobile=document.querySelector(".curriculum-mobile-title");
 mobile.hidden=false;
 view.querySelector(".curriculum-track-icon").hidden=false;
 const summary=view.querySelector(".curriculum-track-summary");
 summary.hidden=false;
 summary.querySelector("[data-track-guide-count]").textContent=cards.length+(cards.length===1?" available guide":" available guides");
 const head=curriculum.querySelector(":scope > h2");
 const header=add("div","curriculum-heading");
 const count=add("p","curriculum-result-count");count.setAttribute("role","status");
 head.before(header);header.append(head,count);
 const filters=add("div","curriculum-filters");
 filters.setAttribute("role","group");filters.setAttribute("aria-label","Filter guides by bookmark");
 const filterbar=search.closest(".curriculum-search");
 filterbar.append(filters);
 search.setAttribute("aria-label","Search "+category+" topics");
 search.placeholder="Search topics…";
 const notice=add("p","curriculum-save-notice");notice.setAttribute("role","status");notice.hidden=true;header.after(notice);
 let state="loading",filter="all";
 const saved=new Set();
 const validKey=/^[a-z0-9-]+\/[a-z0-9-]+$/;
 const entries=[];
 const choices={};
 function toggleFilter(key,label){
  const b=add("button","",label);b.type="button";
  b.addEventListener("click",()=>{filter=key;apply();});
  filters.append(b);choices[key]=b;
 }
 toggleFilter("all","All");
 toggleFilter("saved","Saved");
 toggleFilter("unsaved","Not saved");
 choices.saved.hidden=true;choices.unsaved.hidden=true;
 function apply(){
  const query=search.value.trim().toLowerCase();
  let visible=0;
  for(const row of entries){
   const marked=saved.has(row.key);
   row.card.hidden=!(row.text.includes(query)&&(filter==="all"||(filter==="saved"?marked:!marked)));
   row.card.dataset.saved=String(marked);
   if(!row.card.hidden)visible++;
   row.button.disabled=state==="loading"||state==="unavailable"||!!row.pending;
   if(state==="signed-in")row.button.setAttribute("aria-pressed",String(marked));
   else row.button.removeAttribute("aria-pressed");
   row.button.setAttribute("aria-label",(marked?"Remove bookmark for ":"Bookmark ")+row.title);
   row.button.title=(marked?"Remove bookmark for ":"Bookmark ")+row.title;
   row.button.replaceChildren(svg("bookmark"));
   row.badge.hidden=!marked;
  }
  choices.all.textContent="All ("+entries.length+")";
  choices.saved.textContent="Saved ("+saved.size+")";
  choices.unsaved.textContent="Not saved ("+(entries.length-saved.size)+")";
  for(const [key,b] of Object.entries(choices))b.setAttribute("aria-pressed",String(key===filter));
  count.textContent="Showing "+visible+" of "+entries.length+(entries.length===1?" guide":" guides");
  empty.textContent=filter==="saved"&&!query?"No saved guides in this track.":"No matching guides. Try another search or filter.";
  empty.hidden=visible!==0;
 }
 async function save(row){
  if(state==="guest"){location.assign("/login?guide="+encodeURIComponent(row.key));return;}
  if(state!=="signed-in"||row.pending)return;
  const enabled=!saved.has(row.key);
  row.pending=true;apply();
  try{
   const r=await fetch("/api/v1/learning-state/guides/"+row.key,{
    method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({enabled}),signal:AbortSignal.timeout(8000)
   });
   if(r.status===401){location.assign("/login?guide="+encodeURIComponent(row.key));return;}
   if(!r.ok)throw Error("Bookmark unavailable");
   const payload=await r.json();
   if(payload.topic!==row.key||typeof payload.saved!=="boolean")throw Error("Unexpected bookmark response");
   if(payload.saved)saved.add(row.key);else saved.delete(row.key);
   notice.textContent=payload.saved?"Guide saved.":"Bookmark removed.";
  }catch{notice.textContent="Couldn’t update the bookmark. Try again.";}
  finally{notice.hidden=false;row.pending=false;apply();}
 }
 for(const [i,card] of cards.entries()){
  const link=card.querySelector("a[data-lesson]");
  const heading=card.querySelector("h3");
  const practice=card.querySelector('a[href^="/topic-interview?topic="]');
  const key=link?.getAttribute("href")?.replace("/learning-hub/","");
  if(!heading||!practice||!key||!validKey.test(key))continue;
  if(key==="software-engineering/encapsulation")heading.textContent="Encapsulation & Access Control";
  const title=heading.textContent.trim();
  const articleText=(card.textContent+" "+(card.dataset.search||"")).toLowerCase();
  const titleRow=add("div","curriculum-card-title");
  const badges=add("div","curriculum-card-badges");
  const badge=add("span","curriculum-saved-badge");badge.append(svg("circle-check")," Saved");
  badge.hidden=true;
  const kind=add("span","curriculum-ready-badge","Study guide");
  badges.append(kind,badge);
  heading.before(titleRow);titleRow.append(heading,badges);
  const body=card.firstElementChild;
  body.classList.add("curriculum-card-overview");
  const intro=add("div","curriculum-card-intro");
  const number=add("span","curriculum-number",String(i+1).padStart(2,"0"));
  number.setAttribute("aria-hidden","true");
  body.before(intro);intro.append(number,body);
  const actions=add("div","curriculum-actions");
  const button=add("button","curriculum-bookmark");
  button.type="button";
  link.textContent="Read guide";
  link.setAttribute("aria-label","Read "+title+" guide");
  practice.setAttribute("aria-label","Practice "+title);
  const full=add("span","curriculum-practice-desktop","Practice topic");
  const compact=add("span","curriculum-practice-mobile","Practice");
  practice.replaceChildren(svg("mic"),full,compact);
  card.append(actions);actions.append(button,link,practice);
  const row={card,key,title,text:articleText,button,badge};
  entries.push(row);button.addEventListener("click",()=>save(row));
 }
 async function loadBookmarks(){
  try{
   const r=await fetch("/saved-topics",{redirect:"manual",credentials:"same-origin",signal:AbortSignal.timeout(5000)});
   if(r.type==="opaqueredirect"||r.status===303||r.status===401){state="guest";apply();return;}
   if(!r.ok)throw Error("Saved guides unavailable");
   const doc=new DOMParser().parseFromString(await r.text(),"text/html");
   const list=doc.querySelector(".saved-guides");
   if(!list)throw Error("Saved guides view unavailable");
   const snapshot=new Set([...list.querySelectorAll('button.bookmark[aria-pressed="true"][data-key]')].map(b=>b.dataset.key));
   saved.clear();
   for(const row of entries)if(snapshot.has(row.key))saved.add(row.key);
   state="signed-in";choices.saved.hidden=false;choices.unsaved.hidden=false;
  }catch{
   state="unavailable";filter="all";choices.saved.hidden=true;choices.unsaved.hidden=true;
   notice.hidden=false;notice.textContent="Saved status is unavailable. You can still read and practice guides.";
  }
  apply();
 }
 search.addEventListener("input",apply);
 apply();loadBookmarks();
 addEventListener("pageshow",e=>{if(e.persisted)loadBookmarks();},{signal});

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/curriculum-ui.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
