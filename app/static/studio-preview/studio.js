
(() => {
 "use strict";
 const note=document.getElementById("preview-notice");
 let timer;
 const say=(msg="Preview only. No changes were saved or sent.")=>{
  note.hidden=false;note.textContent=msg;clearTimeout(timer);
  timer=setTimeout(()=>{note.hidden=true;},4400);
 };
 const roots=[...document.querySelectorAll("[data-preview-variant]")];
 for(const root of roots){
  const content=root.querySelector(".studio-content");
  const get=(id)=>root.querySelector('[data-source-id="'+id+'"]');
  const val=(id,v)=>{
   const e=get(id);
   if(!e)return;
   if(e.matches("input,select,textarea"))e.value=v;
   else e.textContent=v;
  };
  const pane=(id)=>{const e=get(id);e?.scrollIntoView({block:"nearest"});};
  const page=document.body.dataset.screen;
  const sourceRows=(test)=>[...content.querySelectorAll("tr")].filter(r=>r.querySelector(test));
  const activeFilters=()=>{
   const field=Array.from(content.querySelectorAll('input[type=search],input[placeholder]')).find(e=>/search/i.test(e.placeholder));
   const q=field?.value.trim().toLowerCase()||"";
   const choices=[...content.querySelectorAll("select")].filter(e=>/filter/i.test(e.dataset.sourceId||"")).map(e=>e.selectedOptions[0]?.textContent.trim().toLowerCase()).filter(x=>x&&!x.startsWith("all")&&x!=="any");
   let rows=sourceRows("td");
   if(!rows.length){
    const candidates=[...content.querySelectorAll("[data-preview-action]")];
    rows=candidates.map(e=>e.closest("article,li")||e.parentElement).filter((e,i,a)=>a.indexOf(e)===i);
   }
   if(rows.length&&(q||choices.length||field))for(const r of rows){
    const txt=r.textContent.toLowerCase();
    r.hidden=!(txt.includes(q)&&choices.every(x=>txt.includes(x)));
   }
  };
  content.addEventListener("input",(e)=>{if(e.target.matches('input[type=search],input[placeholder]')&&/search/i.test(e.target.placeholder))activeFilters();});
  content.addEventListener("change",(e)=>{if(e.target.matches("select")&&/filter/i.test(e.target.dataset.sourceId||""))activeFilters();});
  root.addEventListener("submit",(e)=>{e.preventDefault();say();});
  root.addEventListener("click",(event)=>{
   const el=event.target.closest("button,[data-preview-placeholder]");
   if(!el||el.closest("details.studio-mobile-links")||el.disabled)return;
   event.preventDefault();
   const key=el.dataset.previewAction, args=key?JSON.parse(el.dataset.previewArgs||"[]"):[];
   if(key==="selectUser"){
    const ids=["inspName","inspEmail","inspInitials","inspRole","inspStatus","inspTrack","inspActivity","inspSeen"];
    ids.forEach((s,i)=>val(s,args[i]));pane("inspName");return;
   }
   if(key==="loadQuestion"){
    ["qIdBadge","qPrompt","qRubric","qDiffSelect","qTypeSelect"].forEach((s,i)=>val(s,args[i]));
    val("qDiffBadge",args[3]);pane("qPrompt");return;
   }
   if(key==="inspectSource"){
    ["srcId","srcTitle","srcUrl","srcType","srcTopic","srcBadge","srcHttp"].forEach((s,i)=>val(s,args[i]));
    pane("srcTitle");return;
   }
   if(key==="moveRow"||key==="moveTopic"){
    const row=el.closest("li,tr")||el.parentElement?.parentElement;
    const sibling=args[0]<0?row?.previousElementSibling:row?.nextElementSibling;
    if(row&&sibling&&sibling.parentElement===row.parentElement){
     if(args[0]<0)row.parentElement.insertBefore(row,sibling);
     else row.parentElement.insertBefore(sibling,row);
     el.focus();
    }
    say("Sample display order updated in this preview only.");return;
   }
   if(key==="editCategory"||key==="resetForNew"){
    const fs=[...content.querySelectorAll("input:not([type=search]),textarea")];
    args.slice(0,4).forEach((v,i)=>{if(fs[i])fs[i].value=v;});
    if(key==="resetForNew")fs.forEach(x=>{x.value="";});
    fs[0]?.focus();say("Edit the sample category. Saving is not connected.");return;
   }
   const label=(el.textContent.trim()||el.getAttribute("aria-label")||"").toLowerCase();
   if(page==="ADM-07"&&/^(split|markdown|write|preview)$/.test(label)){
    const md=get("markdown-pane"),pv=get("preview-pane");
    if(md&&pv){
     md.hidden=label==="preview";pv.hidden=label==="write"||label==="markdown";
     for(const b of content.querySelectorAll("button")){
      if(/^(split|markdown|write|preview)$/i.test(b.textContent.trim()))b.setAttribute("aria-pressed",String(b===el));
     }
     return;
    }
   }
   say();
  });
  root.addEventListener("keydown",(e)=>{
   if(e.target.matches("[data-preview-placeholder]")&&(e.key==="Enter"||e.key===" ")){e.preventDefault();e.target.click();}
  });
 }
})();
