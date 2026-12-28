(() => {
 "use strict";
 async function prepare(original,path,signal,targetURL=location.href) {
 const page={"/interview/history":"interview-history","/topic-interview/history":"interview-history","/role-interview/history":"interview-history","/profile":"profile","/settings":"settings"}[path];
 if(!page)return;
 const isTopicHistory=path==="/topic-interview/history"||(path==="/interview/history"&&new URL(targetURL,location.origin).searchParams.get("kind")==="topic");
 const text=(root,selector)=>root.querySelector(selector)?.textContent.trim()||"";
 const tag=(name,value,cls)=>{const el=document.createElement(name);if(value)el.textContent=value;if(cls)el.className=cls;return el;};
 const action=(label,href)=>{const a=tag("a",label,"ref-candidate-link");a.href=href;return a;};
 const nodeList=(root,selector)=>[...root.querySelectorAll(selector)];
 const name=page==="settings"?text(original,"#settings-name"):page==="interview-history"?text(original,"aside .truncate")||"Candidate":text(original,"#main h1");
 const email=page==="settings"?text(original,"#settings-email"):page==="profile"?text(original,'section[aria-label="Candidate profile summary"] p'):"";
 const realRows=nodeList(original,'.session-row');
 const actualSessionSummary=original.querySelector('section[aria-label="Session summary"]');
 const profileForm=original.querySelector('form[action="/guest/setup"],form[action="/interview/setup"]');
 const savedRoles=profileForm?.querySelector('[name="role"]');
 function createRow(row,history){
   const clone=tag("article",null,"ref-candidate-record");
   clone.dataset.kind=row.dataset.kind||"";
   const info=tag("div"),h=tag("h3",text(row,"h2,h3"),"ref-candidate-record-title");
   info.append(h);
   const hasHistory=history&&row.dataset.kind;
   if(hasHistory){
    const meta=row.children[0]?.firstElementChild?.cloneNode(true);
    if(meta)for(const badge of meta.querySelectorAll(".bg-success-container,.bg-light-surface-container"))badge.remove();
    const letters=[meta?.textContent.trim(),text(row,"p")].filter(Boolean);
    if(letters.length>1)info.append(tag("p",letters.filter(x=>x!==h.textContent).join(" · "),"ref-candidate-muted"));
   }else info.append(tag("p",text(row,"p"),"ref-candidate-muted"));
   const actions=tag("div",null,"ref-candidate-actions");
   const status=hasHistory?text(row,'.text-on-success-container,.text-light-on-surface.bg-light-surface-container'):text(row,".session-status");
   if(status)actions.append(tag("span",status,"ref-candidate-state"));
   for(const link of row.querySelectorAll('a[href]:not([hidden])'))actions.append(action(link.textContent.trim(),link.getAttribute("href")));
   clone.append(info,actions);
   return clone;
 }
 function block(main,i){return main.querySelector('[data-ref-block="'+i+'"]');}
 function setMetric(card,label,value){
   if(!card)return;
   const icon=card.querySelector("svg")?.cloneNode(true);
   const title=tag("span",label,"ref-candidate-metric-label");
   if(icon)title.prepend(icon);
   card.replaceChildren(title,tag("strong",value,"ref-candidate-metric"));
 }
 function history(view,main){
   const stats=[...block(main,0).children];
   const real=[...actualSessionSummary?.children||[]];
   for(const x of view.querySelectorAll("span")){
    if(/^\d+ Completed Sessions$/.test(x.textContent.trim()))x.textContent=rowsLabel(realRows.filter(r=>r.dataset.kind===(isTopicHistory?"topic":"role")).length);
   }
   function rowsLabel(n){return n+" saved "+(n===1?"session":"sessions");}
   ["Sessions","Average score","Best score"].forEach((label,i)=>{
    const metric=real[i]?.querySelector('.tabular-nums')?.textContent.trim()||"—";
    setMetric(stats[i],label,metric);
   });
   const list=block(main,view.dataset.refMode==="mobile"?3:2);
   const historyKind=isTopicHistory?"topic":"role";
   const visibleSource=realRows.filter(r=>r.dataset.kind===historyKind);
   const rows=visibleSource.map(r=>createRow(r,true));
   list.replaceChildren(...rows);
   const ready=visibleSource.filter(r=>r.querySelector('a[href^="/interview/results/"],a[href*="-interview/reports/"]')?.textContent.trim()==="View report").length;
   [["Sessions",String(visibleSource.length)],["Reports ready",String(ready)],["In progress",String(visibleSource.filter(r=>r.textContent.includes("In progress")).length)]].forEach(([label,n],i)=>setMetric(stats[i],label,n));
   for(const h of main.querySelectorAll("h1,h2"))if(/Interview History/i.test(h.textContent))h.textContent=historyKind==="topic"?"My Topic Reports":"Role Interview History";
   const empty=tag("p","No matching interviews.","ref-candidate-muted");list.append(empty);
   const kindParam=isTopicHistory?"topic":"role";
   let selected=historyKind;
   const search=main.querySelector('input[type="search"]');
   search?.setAttribute("aria-label","Search interviews");
   const filters=main.querySelector('[id*="signal-filters"]');
   function render(){
    const q=(search?.value||"").trim().toLowerCase();let shown=0;
    for(const row of rows){
     row.hidden=!(row.textContent.toLowerCase().includes(q)&&(selected==="all"||row.dataset.kind===selected));
     if(!row.hidden)shown++;
    }
    empty.hidden=shown>0;
   }
   if(kindParam==="topic"){
    view.classList.add("ref-topic-history");
    const nav=view.querySelector("header");if(nav){
     const title=tag("strong","My Topic Reports");
     const links=tag("div",null,"ref-candidate-actions");
     links.append(action("Topic Workspace","/topic-interview"),action("Topic Progress","/topic-interview/progress"),action("Learning Hub","/learning-introduction"));
     nav.replaceChildren(title,links);
    }
    const topicRows=rows.filter(r=>r.dataset.kind==="topic");
    const ready=topicRows.filter(r=>r.querySelector('a[href^="/interview/results/"],a[href*="-interview/reports/"]')).length;
    [["Topic sessions",String(topicRows.length)],["Reports",String(ready)],["In progress",String(topicRows.length-ready)]].forEach(([label,n],i)=>setMetric(stats[i],label,n));
    rows.filter(r=>r.dataset.kind!=="topic").forEach(r=>r.remove());
    if(filters)filters.hidden=true;
   }
   if(filters)filters.hidden=true;
   search?.addEventListener("input",render);render();
 }
 function profile(view,main){
   const hero=block(main,0);
   const latest=text(original,"#summary-role")||"No role sessions yet";
   const sessionCount=[...original.querySelectorAll('section[aria-label="Candidate profile summary"] span')].find(x=>/^\d+$/.test(x.textContent.trim()))?.textContent.trim()||"0";
   const head=hero.querySelector("h1,h2");
   if(head)head.textContent=name||"Candidate profile";
   for(const el of hero.querySelectorAll("p,span,div")){
    if(el.childElementCount)continue;
    const v=el.textContent.trim();
    if(v==="AR")el.textContent=name.split(/\s+/).slice(0,2).map(w=>w[0]||"").join("")||"IC";
    else if(v==="Profile Readiness")el.textContent="Saved sessions";
    else if(/^\d+%$/.test(v))el.textContent=sessionCount;
    else if(/@example\.com|Ali Raza|Backend Software|Interviews|Profile Complete/i.test(v))el.textContent=v.includes("@")?email:latest;
   }
   const select=main.querySelector("[data-ref-role]");
   if(select&&profileForm&&savedRoles){
    select.replaceChildren(...[...savedRoles.options].map(o=>o.cloneNode(true)));
    select.value=savedRoles.value;select.name="role";select.setAttribute("aria-label","Target role");
    const section=select.closest("section");
    const f=tag("form",null,"ref-candidate-form");f.action="/guest/setup";f.method="get";
    const level=profileForm.querySelector('[name="level"]').cloneNode(true);
    level.setAttribute("aria-label","Experience level");
    const submit=tag("button","Open interview setup","ref-candidate-link");submit.type="submit";
    f.append(select,level,submit);
    const h=section.querySelector("h2,h3");
    section.replaceChildren(...(h?[h]:[]),f);
   }
   for(const section of main.querySelectorAll("section")){
    const h=section.querySelector("h2,h3");
    if(!h)continue;
    const label=h.textContent.trim();
    if(label.includes("Resume / CV"))section.replaceChildren(h,tag("p","Resume uploads are unavailable in this local workspace."));
    if(label.includes("Core Skills"))section.replaceChildren(h,tag("p","Review the preparation skills for your target role before starting."),action("Prepare role","/guest/setup"));
    if(/Tailored Interview Focus|How Alex Mercer/.test(label))section.replaceChildren(h,tag("p","Role interviews use a prepared question set for your selected job role."),action("Role history","/interview/history?kind=role"));
   }
   for(const b of view.querySelectorAll("button")){
    if(/Save Profile/i.test(b.textContent)){b.textContent="Open interview setup";b.addEventListener("click",()=>{const form=main.querySelector("form");if(form)form.requestSubmit();else location.assign("/guest/setup");});}
   }
 }
 function settings(view,main){
   const n=main.querySelector("[data-ref-name]"),e=main.querySelector("[data-ref-email]");
   if(n){n.value=name;n.readOnly=true;}
   if(e){e.value=email;e.readOnly=true;}
   for(const field of main.querySelectorAll('input:not([data-ref-name],[data-ref-email]),select')){
    field.disabled=true;
    if(field.type==="password")field.value="";
    if(field.type==="checkbox")field.checked=false;
    if(field.tagName==="SELECT")field.replaceChildren(new Option("Set up for each interview",""));
   }
   for(const b of view.querySelectorAll("button")){
    const label=b.textContent.trim();
    if(/Save Changes/.test(label)){b.disabled=true;b.textContent="Account details are read-only";}
    if(/Change Password/.test(label)){b.disabled=false;b.addEventListener("click",()=>location.assign("/forgot-password"));}
    if(/Sign Out All Devices/i.test(label)){b.textContent="Sign out";b.dataset.sessionSignout="";}
    if(/Delete Account/.test(label)){b.disabled=true;b.title="Not available here";}
   }
   const deviceNotice=tag("p","Device checks are set up before each interview. Notification preferences aren't connected in this local preview.","ref-candidate-muted");
   main.append(deviceNotice);
   const controls=tag("div",null,"ref-candidate-actions");
   controls.append(action("Career profile","/profile"),action("Open device checks","/guest/setup"),action("Reset password","/forgot-password"));
   const sign=tag("button","Sign out","ref-candidate-link");sign.type="button";sign.dataset.sessionSignout="";
   if(!view.querySelector("[data-session-signout]"))controls.append(sign);
   main.append(controls);
 }

    const response=await fetch("/v2-static/candidate-stitch/"+page+".html",{credentials:"same-origin",signal});
    if(!response.ok)throw Error("Candidate reference unavailable");
    const parsed=new DOMParser().parseFromString(await response.text(),"text/html");
    const views=nodeList(parsed,"[data-ref-mode]");
    if(views.length!==2)throw Error("Candidate reference invalid");
    const mount=tag("div",null,"candidate-source");
    for(const view of views){
     const main=view.querySelector("[data-ref-main]");
     ({"interview-history":history,profile,settings})[page](view,main);
     for(const el of view.querySelectorAll("span,p,strong,div")){
      if(el.childElementCount)continue;
      const value=el.textContent.trim();
      if(value==="Ali Raza"||value==="Ali")el.textContent=name||"Candidate";
      if(value==="AR")el.textContent=name.split(/\s+/).slice(0,2).map(x=>x[0]).join("")||"IC";
      if(/ali\.raza@example\.com/i.test(value))el.textContent=email;
     }
     const menu=view.querySelector("[data-ref-menu]");
     menu?.addEventListener("click",()=>{
      const existing=view.querySelector(".ref-candidate-menu");
      if(existing){existing.hidden=!existing.hidden;menu.setAttribute("aria-expanded",String(!existing.hidden));return;}
      const nav=tag("nav",null,"ref-candidate-menu");nav.setAttribute("aria-label","Workspace navigation");
      for(const [label,url] of [["Practice history","/guest/history"],["Progress","/my-progress"],["Role History","/role-interview/history"],["Profile","/profile"],["Settings","/settings"]])nav.append(action(label,url));
      menu.closest("header")?.after(nav);menu.setAttribute("aria-expanded","true");
     });
     for(const btn of view.querySelectorAll("[data-session-signout]"))btn.addEventListener("click",async()=>{
      btn.disabled=true;
      try{
       const r=await fetch("/api/v1/auth/logout",{method:"POST",credentials:"same-origin"});
       if(!r.ok)throw Error();
       location.assign("/login");
      }catch{btn.textContent="Sign out failed. Try again.";btn.disabled=false;}
     });
     for(const a of view.querySelectorAll('aside a[href],nav[aria-label="Workspace navigation"] a[href],nav[aria-label="Mobile workspace navigation"] a[href]')){
      const path=new URL(a.getAttribute("href"),location.origin).pathname;
      if(path==="/learning-introduction"||path.startsWith("/learning-hub")||path==="/saved-topics"||path==="/saved-questions")a.remove();
     }
     const sidebar=view.querySelector("aside");
     const workspaceNav=sidebar?.querySelector("nav");
     if(workspaceNav&&!workspaceNav.querySelector('a[href="/my-progress"]')&&!view.classList.contains("ref-topic-history")){
      const sample=workspaceNav.querySelector('a[href^="/interview/history"]');
      if(sample){
       const a=sample.cloneNode(true);a.href="/my-progress";a.removeAttribute("aria-current");a.setAttribute("aria-label","Role Progress");
       const span=a.querySelector("span");if(span)span.textContent="Role Progress";
       const svg=a.querySelector("svg");if(svg)svg.innerHTML='<path d="M4 19h16M6 15V9M12 15V4M18 15v-5" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/>';
       sample.after(a);
      }
     }
     for(const a of view.querySelectorAll("a[href]")){
      if(a.textContent.trim()==="Start AI Interview")a.textContent="Start Role Interview";
      const href=a.getAttribute("href");
      if(href==="/dashboard"||href==="/role-interview/dashboard")a.href="/guest/history";
      else if(href==="/interview/setup"||href.startsWith("/interview/setup?role="))a.href=href.replace("/interview/setup",page==="interview-history"?"/role-interview":"/guest/setup");
      else if(href==="/interview/history"||href==="/interview/history?kind=role")a.href="/role-interview/history";
      else if(href==="/my-progress"&&page==="interview-history")a.href="/role-interview/progress";
      else if(href==="/role-interview/progress"&&page!=="interview-history")a.href="/my-progress";
     }
     mount.append(view);
    }
    return mount;
 }
 window.ICCandidatePrepare=prepare;
 async function enhance(){
   try{
    const mount=await prepare(document,location.pathname);
    if(!mount)return;
    const style=document.createElement("link");style.rel="stylesheet";style.href="/v2-static/candidate-stitch/exports.css";
    const extras=document.createElement("link");extras.rel="stylesheet";extras.href="/v2-static/candidate-stitch/parity.css";
    const loaded=s=>new Promise((resolve,reject)=>{s.onload=resolve;s.onerror=reject;document.head.append(s);});
    const prior=Array.from(document.querySelectorAll('link[rel="stylesheet"]:not([href*="stitch-fonts"]):not([href*="partial-navigation"]):not([href*="shared-nav.css"])'));
    await Promise.all([loaded(style),loaded(extras)]);
    for(const link of prior)link.disabled=true;
    const skip=document.createElement("a");skip.textContent="Skip to content";skip.href="#";skip.className="ref-candidate-skip";
    skip.addEventListener("click",ev=>{ev.preventDefault();[...mount.querySelectorAll("[data-ref-main]")].find(el=>el.getClientRects().length)?.focus();});
    document.body.className="candidate-source-active";
    const shared=document.querySelector("body > .ic-shared-nav");document.body.replaceChildren(skip,...(shared?[shared]:[]),mount);
   }catch(error){console.warn("Candidate layout unavailable; original page retained.",error);}
 }
 if(!document.documentElement.hasAttribute("data-ic-loading"))enhance();
})();
