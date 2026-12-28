(() => {
 const start = signal => {
 "use strict";

 const el=(name,value,cls)=>{const node=document.createElement(name);if(value!==undefined)node.textContent=value;if(cls)node.className=cls;return node;};
 const link=(label,href)=>{const node=el("a",label,"practice-progress-link");node.href=href;return node;};
 function validPath(value,regex){try{const u=new URL(value,location.origin);return u.origin===location.origin&&regex.test(u.pathname)?u.pathname:"";}catch{return "";}}
 const reportPath=u=>validPath(u,/^\/(?:interview\/results|(?:topic|role)-interview\/reports)\/\d+$/);
 const isTopicProgress=()=>location.pathname.startsWith("/topic-interview/")||(!location.pathname.startsWith("/role-interview/")&&new URLSearchParams(location.search).get("kind")==="topic");
 const guidePath=u=>{const legacy=validPath(u,/^\/learning-hub\/[a-z0-9-]+\/[a-z0-9-]+$/);if(legacy)return '/v2-static/public-guides/'+legacy.slice('/learning-hub/'.length)+'.html';return validPath(u,/^\/v2-static\/public-guides\/[a-z0-9-]+\/[a-z0-9-]+\.html$/);};

 function assess(root,path){
  if(!root)return null;
  let backend=null;
  try{backend=JSON.parse(root.dataset.backendReport||"null");}catch{}
  if(!backend||backend.rubric!=="reference-coverage-v2"||!Array.isArray(backend.items))return null;
  const rows=[...root.querySelectorAll(".review-turn")];
  const topic=root.dataset.topic||"",role=Boolean(root.dataset.roleId);
  const title=root.dataset.reviewTitle||root.querySelector("h1")?.textContent.trim()||"Practice report";
  const items=rows.map((row,i)=>{
   const question=row.querySelector("h2")?.textContent.trim()||"";
   const answer=(row.querySelector(".ic-report-answer p")||row.querySelector("h3")?.nextElementSibling)?.textContent.trim()||"";
   const guide=guidePath(row.querySelector('a[href^="/learning-hub/"],a[href^="/v2-static/public-guides/"]')?.getAttribute("href"));
   const slug=topic||guide.replace(/^\/v2-static\/public-guides\//,"").replace(/\.html$/,"");
   const saved=backend.items[i];
   const coverage=saved?.question===question?saved.coverage:null;
   return {i,row,guide,question,answer,coverage,feedback:saved?.feedback};
  });
  const known=items.filter(x=>x.coverage),matched=known.reduce((n,x)=>n+x.coverage.matched,0),total=known.reduce((n,x)=>n+x.coverage.total,0);
  return {path,title,items,matched,total,complete:items.length>0&&known.length===items.length,score:known.length===items.length&&total?backend.score:null,transcriptWords:backend.transcript_words};
 }
 function put(root,selector,value){const n=root.querySelector(selector);if(n)n.textContent=value;}
 function draw(root,result){
  put(root,"[data-report-id]","· #"+result.path.split("/").at(-1));
  put(root,"[data-report-score]",result.score===null?"—/100":result.score+"/100");
  put(root,"[data-score-note]",result.score===null?"Incomplete rubric":"Reference coverage");
  put(root,"[data-report-points]",result.total?result.matched+" / "+result.total+" pts":"—");
  put(root,"[data-transcript-words]",String(result.transcriptWords));
  put(root,"[data-report-count]",result.items.filter(x=>x.coverage).length+" / "+result.items.length+" answers checked");
  put(root,"[data-report-calibrated]",result.total?result.matched+" / "+result.total+" matched":"Not available");
  const checked=result.items.filter(x=>x.coverage);
  const factors=[0,1,2].map(i=>checked.length?checked.filter(x=>x.coverage.checks[i]?.detected).length/checked.length:0);
  const axes=[[165,23],[67,193],[263,193]];
  const polygon=root.querySelector("[data-radar-polygon]");
  if(polygon){polygon.toggleAttribute("hidden",!checked.length);if(checked.length)polygon.setAttribute("points",axes.map(([x,y],i)=>[165+(x-165)*factors[i],135+(y-135)*factors[i]].join(",")).join(" "));}
  root.querySelectorAll("[data-skill]").forEach(n=>n.textContent=checked.length?Math.round(100*factors[Number(n.dataset.skill)])+"%":"—");
  put(root,"[data-chart-note]",checked.length?"Matches for each of the three expected answer points across submitted questions.":"No matching question rubric is available.");
  const timeline=root.querySelector("[data-timeline]");
  if(timeline){timeline.replaceChildren();for(const item of result.items){
   const bar=el("div",undefined,"ic-timeline-bar"),stack=el("div",undefined,"ic-timeline-column"),fill=el("div",undefined,"ic-timeline-fill");
   const score=item.coverage?.score;fill.dataset.empty=String(score===undefined);
   if(score!==undefined)fill.style.height=score+"%";
   fill.append(el("span",score===undefined?"—":score+"%","ic-timeline-value"));stack.append(fill);bar.append(stack,el("span","Q"+(item.i+1),"ic-timeline-label"));timeline.append(bar);
  }}
 }
 function recommendationList(target,result){
  target.replaceChildren();
  const misses=result.items.filter(x=>x.coverage&&x.coverage.checks.some(c=>!c.detected));
  for(const x of misses){
   const item=el("li",undefined,"ic-auto-recommendation");
   item.append(el("strong","Q"+(x.i+1)+": Focus on these points"),el("p",x.coverage.checks.filter(c=>!c.detected).map(c=>c.label).join(" · ")));
   if(x.guide)item.append(link("Review the relevant guide",x.guide));
   target.append(item);
  }
  if(!misses.length&&result.complete)target.append(el("li","All reference points were detected. Revisit the outlines to verify your reasoning; coverage alone does not prove correctness."));
  if(!result.complete)target.append(el("li","Some questions do not have a matching local rubric. Open their outlines for guidance."));
 }
 function runReport(root){
  const path=reportPath(location.pathname);
  const result=assess(root,path);
  if(!result){put(root,"[data-report-count]","Server evaluation unavailable");return;}
  draw(root,result);
  for(const item of result.items){
   const row=item.row;row.id="review-question-"+(item.i+1);
   const label=row.querySelector("h3"),answer=label?.nextElementSibling;
   if(label&&answer&&answer.tagName==="P"&&!label.closest(".ic-report-answer")){
    const block=el("div",undefined,"ic-report-answer");label.before(block);block.append(label,answer);
   }
   const assessment=el("section",undefined,"ic-auto-assessment");
   assessment.setAttribute("aria-label","Automatic reference coverage");
   const head=el("div",undefined,"ic-auto-heading");
   head.append(el("h3","Automatic answer check"),el("span",item.coverage?item.coverage.matched+" / "+item.coverage.total+" points":"Not evaluated","ic-report-badge"));
   assessment.append(head);
   if(!item.coverage){
    assessment.append(el("p","This question has no matching local reference rubric. Use the answer outline below.","ic-auto-note"));
   }else{
    const list=el("ul",undefined,"ic-auto-checks");
    for(const check of item.coverage.checks){
     const li=el("li",undefined,"ic-auto-check "+(check.detected?"matched":"missing"));
     li.append(el("span",check.detected?"✓":"–","ic-auto-icon"),el("span",check.label),el("small",check.detected?("Evidence: "+check.evidence):"Not detected"));list.append(li);
    }
    assessment.append(list,el("p",item.feedback||"Review the reference outline.","ic-auto-note"));
   }
   row.append(assessment);
  }
  const side=root.querySelector(".review-side .review-next");
  if(side){
   const panel=el("section",undefined,"auth-card practice-report-next");panel.id="practice-report-next";
   panel.append(el("h2","What to work on next"),el("p","Based on the missing points in your submitted answers."));
   const list=el("ul",undefined,"practice-next-list");recommendationList(list,result);panel.append(list);
   side.prepend(panel);
  }
  const checklist=root.querySelector(".review-focus");if(checklist)checklist.hidden=true;
 }
 async function runProgress(root){
  const target=root.querySelector("#practice-progress-output"),status=root.querySelector("#practice-progress-status");
  if(!target||!status)return;
  status.textContent="Loading saved interview results…";
  try{
   const historyKind=isTopicProgress()?"topic":"role";
   const r=await fetch("/"+historyKind+"-interview/history",{credentials:"same-origin",cache:"no-store",signal});
   if(!r.ok||r.redirected||signal.aborted)throw Error();
   const doc=new DOMParser().parseFromString(await r.text(),"text/html");
   const rows=[...doc.querySelectorAll(".session-row[data-kind]")].filter(r=>r.dataset.kind===historyKind);
   const completed=[];
   for(const row of rows){
    const path=reportPath([...row.querySelectorAll('a[href^="/interview/results/"],a[href*="-interview/reports/"]')].find(a=>!a.hidden)?.getAttribute("href"));
    if(!path)continue;
    const kind=row.dataset.kind,title=row.querySelector("h2")?.textContent.trim()||"Interview";
    const visibleScore=row.querySelector(".row-score:not([hidden]) span:last-child")?.textContent.trim();
    completed.push({path,kind,title,visibleScore,result:null});
   }
   const recent=completed.slice(0,6);
   for(let i=0;i<recent.length;i+=3){
    await Promise.all(recent.slice(i,i+3).map(async item=>{
     if(!["topic","role"].includes(item.kind))return;
     try{
      const res=await fetch(item.path,{credentials:"same-origin",cache:"no-store",signal});
      if(!res.ok||res.redirected)return;
      const html=new DOMParser().parseFromString(await res.text(),"text/html");
      item.result=assess(html.querySelector(".demo-review"),item.path);
     }catch{}
    }));
    if(signal.aborted)return;
   }
   target.replaceChildren();
   const results=recent.filter(item=>item.result?.score!==null&&item.result?.score!==undefined);
   const metrics=el("dl",undefined,"practice-progress-metrics");
   for(const [label,value] of [["Saved sessions",rows.length],["Completed with a report",completed.length],["Recently checked",results.length]]){
    const card=el("div");card.append(el("dt",label),el("dd",String(value)));metrics.append(card);
   }
   target.append(metrics);
   if(!recent.length){target.append(el("p","Finish an interview to get your automatic report."),link("Start interview practice","/"+historyKind+"-interview"));}
   else{
    target.append(el("h3",historyKind==="role"?"Recent Role Interview Results":"Recent Topic Interview Results"));
    const list=el("ul",undefined,"practice-results-list");
    for(const item of recent){
     const row=el("li"),text=el("div"),score=item.result?.score;
     text.append(el("strong",item.title),el("p",Number.isInteger(score)?"Reference coverage: "+score+"/100":item.visibleScore?"Existing evaluation: "+item.visibleScore:"Reference check unavailable"));
     row.append(text,link("Open report",item.path));list.append(row);
    }
    target.append(list);
    const latest=results[0],older=latest&&results.slice(1).find(x=>x.kind===latest.kind&&x.title===latest.title&&x.result.total===latest.result.total);
    if(older){const delta=latest.result.score-older.result.score;target.append(el("p",latest.title+": "+older.result.score+" → "+latest.result.score+"/100 on your last two comparable reference checks ("+(delta>0?"+":"")+delta+" points)."));}
    if(latest){const recs=el("ul",undefined,"practice-next-list");recommendationList(recs,latest.result);target.append(el("h3","What to work on next"),recs);}
   }
   status.textContent="Reference checks are generated by the server from your saved answers; they are not an AI correctness or hiring grade.";
  }catch{if(!signal.aborted)status.textContent="Interview results could not load. You can still open Interview History.";}
 }
 const report=document.querySelector(".demo-review");if(report)runReport(report);
 const progress=document.querySelector('.personal[data-view="progress"] #interview-progress-panel');
 if(progress){
  const topicProgress=isTopicProgress();
  const panel=progress.closest(".personal");
  if(panel){
   const title=panel.querySelector("h1");if(title)title.textContent=topicProgress?"Topic Interview Progress":"Role Interview Progress";
   const intro=panel.querySelector("p.muted");if(intro)intro.textContent=topicProgress?"Your private topic interview results and improvement suggestions.":"Track your role interview sessions, reference coverage and preparation progress.";
  }
  const bar=document.querySelector(".ic-bar strong");if(bar)bar.textContent=topicProgress?"Topic Progress":"Role Progress";
  const hlink=progress.querySelector('a[href^="/interview/history"],a[href^="/role-interview/history"],a[href^="/topic-interview/history"]');if(hlink){hlink.href=topicProgress?"/topic-interview/history":"/role-interview/history";hlink.textContent=topicProgress?"My Topic Reports":"Role History";}
  if(topicProgress){
   document.body.classList.add("topic-progress-view");
   const header=el("header",undefined,"topic-progress-header");
   header.append(link("Learning Hub","/learning-introduction"),el("strong","Topic Interview Progress"),link("Topic workspace","/topic-interview"),link("My Topic Reports","/topic-interview/history"));
   document.body.prepend(header);
  }
  progress.hidden=false;const heading=progress.querySelector("#interview-progress-title");
  if(heading)heading.textContent=isTopicProgress()?"Topic Interview Progress":"Role Interview Progress";
  runProgress(progress);
 }
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/practice-progress.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")){
  const scope=window.ICPageScope ||= new AbortController();start(scope.signal);
 }
})();
