(() => {
 "use strict";
 const $=id=>document.getElementById(id), NS="http://www.w3.org/2000/svg";
 let view="bar",selected=null,data={overall:null,points:[]};
 const fmt=v=>v===null||v===undefined?"Not scored":v+" / 100";
 function svg(tag,attrs={},label){const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(label!==undefined)el.textContent=label;return el;}
 function text(parent,x,y,t,opts={}){parent.append(svg("text",{x,y,"text-anchor":"middle",class:"ic-score-svg-label",...opts},t));}
 function line(parent,x1,y1,x2,y2,attrs={}){parent.append(svg("line",{x1,y1,x2,y2,stroke:"#D8DFEC","stroke-width":1,...attrs}));}
 function note(parent,label){text(parent,320,108,label,{"font-size":14});}
 function grid(parent){for(const score of [0,25,50,75,100]){const y=190-score*1.6;line(parent,45,y,606,y);text(parent,26,y+4,String(score));}}
 function point(el,p){el.classList.add("ic-score-graph-point");el.setAttribute("data-question",p.q);el.setAttribute("tabindex","0");el.setAttribute("role","button");el.setAttribute("aria-label","Question "+p.q+": "+fmt(p.score));el.append(svg("title",{},"Q"+p.q+" | "+fmt(p.score)));return el;}
 function mark(parent,p,x,y,fill="#006A61"){parent.append(point(svg("circle",{cx:x,cy:y,r:selected===p.q?6:4.5,fill,stroke:"#fff","stroke-width":2}),p));}
 function bar(parent,points){
  grid(parent);if(!points.length){note(parent,"No submitted answers to assess yet.");return;}
  const step=555/points.length,w=Math.min(90,step*.58);
  points.forEach((p,i)=>{const x=48+step*(i+.5),v=p.score;text(parent,x,208,"Q"+p.q);
   if(v===null){parent.append(point(svg("rect",{x:x-w/2,y:30,width:w,height:160,rx:5,fill:"#eef2f8",stroke:"#bac9da","stroke-dasharray":"5 4"}),p));text(parent,x,114,"N/A",{"font-size":10});return;}
   const y=190-v*1.6;if(v===0){mark(parent,p,x,190);text(parent,x,182,"0",{"font-size":10});return;}
   parent.append(point(svg("rect",{x:x-w/2,y,width:w,height:v*1.6,rx:5,fill:selected===p.q?"#1E40AF":"#006A61"}),p));text(parent,x,y-5,String(v),{class:"ic-score-svg-value"});
  });
 }
 function radar(parent,points){
  const measured=points.filter(p=>p.score!==null);
  const axes=measured.length>=3?measured:points;
  if(axes.length<3){note(parent,"Radar needs at least three planned or assessed questions.");return;}
  const n=axes.length,cx=320,cy=111,r=82;
  function xy(i,v){const a=-Math.PI/2+2*Math.PI*i/n;return [cx+Math.cos(a)*r*v/100,cy+Math.sin(a)*r*v/100];}
  for(const level of [20,40,60,80,100])parent.append(svg("polygon",{points:axes.map((_,i)=>xy(i,level).join(",")).join(" "),fill:"none",stroke:"#D8DFEC","stroke-width":1}));
  axes.forEach((p,i)=>{const o=xy(i,100),l=xy(i,123);line(parent,cx,cy,o[0],o[1]);text(parent,l[0],l[1]+4,"Q"+p.q,{"font-size":10});});
  if(measured.length<3){note(parent,"No radar score yet");return;}
  parent.append(svg("polygon",{points:measured.map((p,i)=>xy(i,p.score).join(",")).join(" "),fill:"#E3F4F1","fill-opacity":.8,stroke:"#006A61","stroke-width":2}));
  measured.forEach((p,i)=>{const [x,y]=xy(i,p.score);mark(parent,p,x,y,selected===p.q?"#1E40AF":"#006A61");});
 }
 function trend(parent,points){
  grid(parent);if(!points.length){note(parent,"No submitted answers to inspect yet.");return;}
  const step=555/Math.max(1,points.length-1),x=i=>points.length===1?320:48+i*step;
  const paced=points.filter(p=>p.pace!==null),maxPace=paced.length?Math.max(50,Math.ceil(Math.max(...paced.map(p=>p.pace))/50)*50):null;
  if(maxPace){text(parent,615,20,"wpm",{"font-size":10});for(const portion of [0,.5,1])text(parent,623,194-portion*160,String(Math.round(maxPace*portion)),{"font-size":10});}
  points.forEach((p,i)=>{text(parent,x(i),208,"Q"+p.q);
   if(i>0){const prev=points[i-1];if(prev.score!==null&&p.score!==null)line(parent,x(i-1),190-prev.score*1.6,x(i),190-p.score*1.6,{stroke:"#006A61","stroke-width":2.5});if(maxPace&&prev.pace!==null&&p.pace!==null)line(parent,x(i-1),190-prev.pace/maxPace*160,x(i),190-p.pace/maxPace*160,{stroke:"#1E40AF","stroke-width":2,"stroke-dasharray":"5 4"});}
  });
  points.forEach((p,i)=>{if(p.score!==null)mark(parent,p,x(i),190-p.score*1.6);if(maxPace&&p.pace!==null){const dot=svg("circle",{cx:x(i),cy:190-p.pace/maxPace*160,r:4,fill:"#1E40AF"});dot.append(svg("title",{},"Estimated capture pace "+p.pace+" wpm"));parent.append(dot);}if(p.score===null&&p.pace===null)text(parent,x(i),176,"N/A",{"font-size":10});});
  if(!maxPace)text(parent,470,18,"No capture timing available",{"font-size":10});
 }
 function inspect(){
  const p=data.points.find(p=>p.q===selected);
  $("inspector-title").textContent=p?"Question "+p.q:"Overall";$("inspector-score").textContent=fmt(p?p.score:data.overall);
  $("inspector-note").textContent=p?(p.prompt?p.prompt+" — ":"")+p.status+". "+(p.score===null&&p.planned_labels?.length?"Planned criteria: "+p.planned_labels.join(", ")+". ":"")+(p.criteria?p.matched+" of "+p.criteria+" rubric criteria demonstrated. ":"No numerical reference score. ")+(p.seconds!==null?"Capture time: "+p.seconds+"s. ":"No captured timing. ")+(p.pace!==null?"Estimated pace: "+p.pace+" wpm including pauses.":""):"Select any question to inspect its measured criteria and timing. Scores reflect saved rubric coverage, not hiring readiness.";
  for(const pt of document.querySelectorAll(".ic-score-graph-point"))pt.setAttribute("data-active",String(Number(pt.dataset.question)===selected));
  for(const btn of document.querySelectorAll("#graph-question-controls button"))btn.setAttribute("aria-pressed",String(Number(btn.dataset.question)===selected));
 }
 function render(){
  const root=$("guest-report");if(!root)return;
  try{data=JSON.parse(root.dataset.chart);}catch{data={overall:null,points:[]};}
  if(selected!==null&&!data.points.some(p=>p.q===selected))selected=null;
  for(const t of document.querySelectorAll("[data-graph-tab]")){
   const on=t.dataset.graphTab===view;t.setAttribute("aria-selected",String(on));t.tabIndex=on?0:-1;t.setAttribute("aria-controls","graph-view-"+t.dataset.graphTab);
   t.classList.remove("bg-cobalt","text-surface-white");if(on)t.classList.add("bg-cobalt","text-surface-white");
   $("graph-view-"+t.dataset.graphTab).hidden=!on;
  }
  const graph=$("score-svg-"+view);graph.replaceChildren();({bar,radar,line:trend}[view])(graph,data.points);
  const controls=$("graph-question-controls");controls.replaceChildren(...data.points.map(p=>{const b=document.createElement("button");b.type="button";b.dataset.question=p.q;b.textContent="Q"+p.q;b.setAttribute("aria-label","Inspect question "+p.q);return b;}));inspect();
 }
 const root=$("guest-report");if(!root)return;
 let originalHero=null;
 function readHero(){
   originalHero={value:$("report-hero-value")?.textContent,unit:$("report-hero-unit")?.textContent,label:$("report-hero-label")?.textContent,note:$("report-hero-note")?.textContent,offset:$("report-hero-ring")?.getAttribute("stroke-dashoffset")};
 }
 function chooseHero(key){
   let map={};try{map=JSON.parse(root.dataset.detailHero||"{}")}catch{}
   const detail=map[key],strip=$("report-detail-strip"),banner=root.querySelector(".ic-report-evidence-banner");
   if(!strip||!originalHero)return;
   strip.hidden=!detail;if(banner)banner.hidden=!!detail;
   const points=$("report-hero-points");if(points)points.hidden=!!detail;
   if(detail){
     strip.replaceChildren();
     for(const [name,value] of detail.items){const box=document.createElement("div"),label=document.createElement("span"),strong=document.createElement("strong");label.textContent=name;strong.textContent=value;box.append(label,strong);strip.append(box)}
     $("report-hero-value").textContent=detail.value;$("report-hero-unit").textContent=detail.unit;$("report-hero-label").textContent=detail.label;$("report-hero-note").textContent=detail.description;
     $("report-hero-ring").setAttribute("stroke-dashoffset",detail.percent==null?"263.89":String(263.89*(1-detail.percent/100)));
   }else{
     $("report-hero-value").textContent=originalHero.value;$("report-hero-unit").textContent=originalHero.unit;$("report-hero-label").textContent=originalHero.label;$("report-hero-note").textContent=originalHero.note;$("report-hero-ring").setAttribute("stroke-dashoffset",originalHero.offset);
   }
 }
 readHero();
 const headings={analytics:"Complete Interview Report",breakdown:"Breakdown & Strengths",agents:"Four-Agent Review",stress:"Fear & Stress Analysis",expression:"Expression & Camera Analysis",confidence:"Confidence & Delivery Analysis",accuracy:"Agent Accuracy & Verification",questions:"All Questions - Transcript & Evidence",goals:"Goals & Next Drill",articles:"Prep Articles",history:"Interview History - Progress & Evidence"};
 let originalSummary=$("report-hero-summary")?.textContent.trim()||"";
 const categorySummary={agents:"Four review perspectives based on saved reference evidence, captured delivery and optional lighting observations.",stress:"Review captured timing and filler words. No fear, stress, response latency or separate pauses are inferred.",expression:"Review optional camera lighting observations. Facial expressions, emotion, gaze and posture are not scored.",confidence:"Review estimated capture pace and filler tokens. Confidence itself is not measured.",accuracy:"Inspect actual reference evidence and unavailable agent-verification measurements. No artificial accuracy percentage is reported.",questions:"Inspect every submitted answer, exact saved reference evidence and available coaching.",goals:"Choose the next practice using the recorded improvement priorities.",articles:"Read preparation guides linked to this interview.",history:"Review your actual saved sessions, quick previews and like-for-like reference progress."};
 let category=Object.hasOwn(headings,location.hash.slice(1))?location.hash.slice(1):"analytics";
 let sectionsExpanded=false;
 function syncSections(){
  const bar=$("report-desktop-categories"),toggle=$("report-sections-toggle");
  if(!bar||!toggle)return;
  bar.dataset.expanded=String(sectionsExpanded);
  toggle.setAttribute("aria-expanded",String(sectionsExpanded));
  const label=toggle.querySelector("span");if(label)label.textContent=sectionsExpanded?"Show fewer":"All 11 sections";
 }
 function showActiveChip(){
  if(!matchMedia("(max-width:720px)").matches||sectionsExpanded)return;
  const nav=$("report-category-tabs"),tab=$("category-"+category);
  if(!nav||!tab)return;
  requestAnimationFrame(()=>{
   const a=tab.getBoundingClientRect(),b=nav.getBoundingClientRect();
   if(a.left<b.left+2||a.right>b.right-2)nav.scrollBy({left:a.left-b.left-8,behavior:"auto"});
  });
 }
 syncSections();
 function choose(key,{focus=false,scroll=false,updateURL=true}={}){
   if(!Object.hasOwn(headings,key))return;category=key;
   for(const btn of root.querySelectorAll("[data-category-tab]")){
     const on=btn.dataset.categoryTab===key;btn.setAttribute("aria-selected",String(on));btn.tabIndex=on?0:-1;
     btn.classList.toggle("bg-cobalt",on);btn.classList.toggle("text-surface-white",on);btn.classList.toggle("font-semibold",on);
     btn.classList.toggle("bg-canvas",!on);btn.classList.toggle("border",!on);btn.classList.toggle("border-border-hairline",!on);btn.classList.toggle("text-ink-muted",!on);
   }
   for(const panel of root.querySelectorAll("[data-category-panel]"))panel.hidden=panel.dataset.categoryPanel!==key;
   $("report-heading").textContent=headings[key];chooseHero(key);
   const summary=$("report-hero-summary");if(summary)summary.textContent=categorySummary[key]||originalSummary;
   const caption=$("report-category-caption");if(caption)caption.textContent="Report Categories \u2014 viewing "+(key==="analytics"?"Quick Analytics":headings[key]);
   if(updateURL&&location.hash!=="#"+key)history.replaceState(null,"",location.pathname+location.search+"#"+key);
   if(key==="analytics")render();
   const next=$( "report-next-category" );if(next){const keys={stress:"expression",expression:"confidence",confidence:"accuracy",accuracy:"questions",questions:"history",history:"analytics",agents:"stress"};const k=keys[key]||"analytics";next.dataset.jumpTab=k;next.querySelector("span:last-child").textContent=k==="analytics"?"Quick Feedback":k==="questions"?"All Questions":k==="history"?"Interview History":headings[k];}
   if(key==="history")filterHistory();
   const tab=$("category-"+key);if(focus)tab?.focus({preventScroll:true});showActiveChip();
   if(scroll)tab?.closest("nav")?.scrollIntoView({block:"nearest",behavior:"auto"});
 }
 function filterHistory(){
   const q=($("report-history-search")?.value||"").trim().toLowerCase(),mode=$("report-history-mode")?.value||"",status=$("report-history-status")?.value||"";
   const records=[...root.querySelectorAll("[data-history-record]")];let count=0;
   for(const row of records){const show=(!q||row.textContent.toLowerCase().includes(q))&&(!mode||row.dataset.mode===mode)&&(!status||row.dataset.status===status);row.hidden=!show;if(show)count++;}
   const label=$("report-history-count");if(label)label.textContent=count+" matching session"+(count===1?"":"s");
   const empty=$("report-history-empty");if(empty)empty.hidden=count>0||records.length===0;
 }
 function previewHistory(btn){
   let value;try{value=JSON.parse(btn.dataset.historyPreview);}catch{return;}
   const target=$("report-history-preview");if(!target)return;
   for(const [id,key] of [["history-preview-title","title"],["history-preview-meta","meta"],["history-preview-note","note"],["history-preview-score","score"]])$(id).textContent=value[key]||"";
   if(/^\/guest\/report\/[0-9a-f]{32}#questions$/.test(value.url))$("history-preview-report").setAttribute("href",value.url);
   target.hidden=false;target.scrollIntoView({block:"nearest",behavior:"auto"});
 }
 document.addEventListener("input",e=>{if(e.target.id==="report-history-search")filterHistory()});
 document.addEventListener("change",e=>{if(["report-history-mode","report-history-status"].includes(e.target.id))filterHistory()});
 function answerChoose(card,key){
  card.querySelectorAll("[data-answer-tab]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.answerTab===key)));
  card.querySelectorAll("[data-answer-panel]").forEach(p=>p.hidden=p.dataset.answerPanel!==key);
 }
 document.addEventListener("click",ev=>{
   if(ev.target.closest("#report-sections-toggle")){sectionsExpanded=!sectionsExpanded;syncSections();showActiveChip();return;}
   const preview=ev.target.closest("[data-history-preview]");if(preview){previewHistory(preview);return;}
   const tab=ev.target.closest("[data-category-tab]");if(tab){const changed=category!==tab.dataset.categoryTab;if(matchMedia("(max-width:720px)").matches){sectionsExpanded=false;syncSections();}choose(tab.dataset.categoryTab);if(changed)window.dispatchEvent(new CustomEvent("ic:report-category",{detail:{key:tab.dataset.categoryTab}}));return;}
   const jump=ev.target.closest("[data-jump-tab]");if(jump){const question=Number(jump.dataset.jumpQuestion);choose(jump.dataset.jumpTab,{focus:!question,scroll:!question});if(question){const card=root.querySelectorAll("[data-report-question]")[question-1];if(card){card.open=true;const summary=card.querySelector("summary");summary?.focus({preventScroll:true});card.scrollIntoView({block:"nearest",behavior:"auto"});}}return;}
   const a=ev.target.closest('a[href="#analytics"]');if(a){ev.preventDefault();choose("analytics",{focus:true,scroll:true});return;}
   const gtab=ev.target.closest("[data-graph-tab]");if(gtab){view=gtab.dataset.graphTab;render();return;}
   const point=ev.target.closest("[data-question]");if(point&&point.closest("#panel-analytics")){selected=Number(point.dataset.question);inspect();return;}
   const answer=ev.target.closest("[data-answer-tab]");if(answer)answerChoose(answer.closest("[data-report-question]"),answer.dataset.answerTab);
 });
 document.addEventListener("keydown",ev=>{
   const cat=ev.target.closest("[data-category-tab]"),graphTab=ev.target.closest("[data-graph-tab]");
   if((cat||graphTab)&&["ArrowLeft","ArrowRight","Home","End"].includes(ev.key)){
     ev.preventDefault();const tabs=[...root.querySelectorAll(cat?"[data-category-tab]":"[data-graph-tab]")],i=tabs.indexOf(cat||graphTab);
     const next=ev.key==="Home"?0:ev.key==="End"?tabs.length-1:(i+(ev.key==="ArrowRight"?1:-1)+tabs.length)%tabs.length;
     if(cat){choose(tabs[next].dataset.categoryTab,{focus:true});window.dispatchEvent(new CustomEvent("ic:report-category",{detail:{key:tabs[next].dataset.categoryTab}}));}else{view=tabs[next].dataset.graphTab;render();tabs[next].focus();}
   }
   const point=ev.target.closest(".ic-score-graph-point");if(point&&(ev.key==="Enter"||ev.key===" ")){ev.preventDefault();selected=Number(point.dataset.question);inspect();}
 });
 window.addEventListener("hashchange",()=>choose(location.hash.slice(1)||"analytics",{updateURL:false}));
 choose(category,{updateURL:false});
 // Preserve the selected category, graph, open answer and transcript view while saved feedback is updated.
 let last=Number(root.dataset.reviewPending),retries=0,reviewStarted=Date.now(),syncing=false;
 function reviewFailed(message){root.dataset.reviewSync="failed";const status=$("report-review-status");if(status)status.textContent=message;const retry=$("report-review-retry");if(retry)retry.hidden=false;}
 document.addEventListener("click",e=>{if(e.target.closest("#report-review-retry")){delete root.dataset.reviewSync;const retry=$("report-review-retry");if(retry)retry.hidden=true;$("report-review-status").textContent="Checking saved feedback…";retries=0;last=null;reviewStarted=Date.now();sync();}});

 async function sync(){
   if(!root.isConnected||root.dataset.pending!=="true"||syncing)return;
   if(Date.now()-reviewStarted>90000){reviewFailed("Optional coaching is still syncing. Saved reference evidence is ready; retry when you want to check again.");return;}
   syncing=true;
   try{
     const response=await fetch("/api/v1/guest-interviews/"+root.dataset.reportSession,{cache:"no-store"});if(!response.ok){if(response.status===401||response.status===404){reviewFailed("Feedback is unavailable. Sign in again if your session expired; saved answers remain unchanged.");return;}throw Error("Status unavailable");}
     const state=await response.json();
     if(last!==state.reviewing||!state.waiting){
       const page=await fetch(location.pathname,{cache:"no-store"});if(!page.ok)throw Error("Report unavailable");
       const doc=new DOMParser().parseFromString(await page.text(),"text/html"),fresh=doc.querySelector("#guest-report");if(!fresh)throw Error("Report unavailable");
       const opened=[...root.querySelectorAll("[data-report-question]")].map(d=>({open:d.open,tab:d.querySelector('[data-answer-tab][aria-pressed="true"]')?.dataset.answerTab||"transcript"}));
       const focus=document.activeElement,focusKey=focus?.id,scroll=window.scrollY;
       const filters=["report-history-search","report-history-mode","report-history-status"].map(id=>[id,$(id)?.value||""]);
       originalSummary=fresh.querySelector("#report-hero-summary")?.textContent.trim()||originalSummary;
       if(!window.ICPatchFeedback?.(root,fresh))throw Error("Patch unavailable");
       readHero();syncSections();filters.forEach(([id,val])=>{if($(id))$(id).value=val});choose(category,{updateURL:false});
       root.querySelectorAll("[data-report-question]").forEach((card,i)=>{if(opened[i]){card.open=opened[i].open;answerChoose(card,opened[i].tab);}});
       if(focusKey&&document.activeElement!==focus)$(focusKey)?.focus({preventScroll:true});
       if(Math.abs(window.scrollY-scroll)>1)window.scrollTo(0,scroll);
       last=Number(root.dataset.reviewPending);
     }
     retries=0;if(root.dataset.pending==="true")setTimeout(sync,2500);
   }catch{if(++retries<8)setTimeout(sync,4000);else reviewFailed("Could not refresh optional coaching. Saved reference evidence is still available. Retry when ready.");}
   finally{syncing=false;}
 }
 if(root.dataset.pending==="true")setTimeout(sync,1200);
})();
