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
  $("inspector-note").textContent=p?(p.prompt?p.prompt+" — ":"")+p.status+". "+(p.score===null&&p.planned_labels?.length?"Planned criteria: "+p.planned_labels.join(", ")+". ":"")+(p.criteria?p.matched+" of "+p.criteria+" reference criteria demonstrated. ":"No numerical reference score. ")+(p.seconds!==null?"Capture time: "+p.seconds+"s. ":"No captured timing. ")+(p.pace!==null?"Estimated pace: "+p.pace+" wpm including pauses.":""):"Select any question to inspect its measured criteria and timing. Scores reflect reference coverage, not hiring readiness.";
  for(const pt of document.querySelectorAll(".ic-score-graph-point"))pt.setAttribute("data-active",String(Number(pt.dataset.question)===selected));
  for(const btn of document.querySelectorAll("#graph-question-controls button"))btn.setAttribute("aria-pressed",String(Number(btn.dataset.question)===selected));
 }
 function render(){
  const root=$("guest-score");if(!root)return;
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
 const modal=$("auth-modal"),header=$("header-auth-btn");let opener=null;
 function openModal(){const saved=$("saved-report-link");if(saved){saved.click();return;}const claim=$("guest-claim");if(claim){claim.click();return;}opener=document.activeElement;modal.hidden=false;header.setAttribute("aria-expanded","true");$("close-auth-modal").focus();}
 function closeModal(){modal.hidden=true;header.setAttribute("aria-expanded","false");opener?.focus();}
 document.addEventListener("click",e=>{
   const tab=e.target.closest("[data-graph-tab]");if(tab){view=tab.dataset.graphTab;render();return;}
   const p=e.target.closest("[data-question]");if(p&&p.closest("#guest-score")){selected=Number(p.dataset.question);inspect();if(p.hasAttribute("data-plan-inspect"))$("analytics-heading")?.scrollIntoView({block:"start",behavior:"smooth"});return;}
   if(e.target.closest("#header-auth-btn"))openModal();
   if(e.target.closest("#close-auth-modal,#cancel-auth-modal")||e.target===modal)closeModal();
   const claim=e.target.closest('a[href="#guest-claim"]');if(claim&&$("guest-claim")){e.preventDefault();$("guest-claim").click();}
 });
 document.addEventListener("keydown",e=>{
   if(!modal.hidden){if(e.key==="Escape"){e.preventDefault();closeModal();}else if(e.key==="Tab"){const controls=[...modal.querySelectorAll("button,a[href]")];if(!controls.length)return;if(e.shiftKey&&document.activeElement===controls[0]){e.preventDefault();controls.at(-1).focus();}else if(!e.shiftKey&&document.activeElement===controls.at(-1)){e.preventDefault();controls[0].focus();}}return;}
   const tab=e.target.closest("[data-graph-tab]");if(tab&&["ArrowLeft","ArrowRight","Home","End"].includes(e.key)){e.preventDefault();const tabs=[...document.querySelectorAll("[data-graph-tab]")],i=tabs.indexOf(tab);const next=e.key==="Home"?0:e.key==="End"?tabs.length-1:(i+(e.key==="ArrowRight"?1:-1)+tabs.length)%tabs.length;view=tabs[next].dataset.graphTab;render();tabs[next].focus();}
   const point=e.target.closest(".ic-score-graph-point");if(point&&(e.key==="Enter"||e.key===" ")){e.preventDefault();selected=Number(point.dataset.question);inspect();}
 });
 window.ICInitQuickScore=render;render();
})();
