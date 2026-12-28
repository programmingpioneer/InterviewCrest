(() => {
 "use strict";
 let root=document.querySelector(".ic-full-report");if(!root)return;
 function wire(selected=[]){
  [...root.querySelectorAll("[data-report-question]")].forEach((card,index)=>{
   const tabs=[...card.querySelectorAll("[data-report-tab]")],panels=[...card.querySelectorAll("[data-report-panel]")];
   function select(key){tabs.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.reportTab===key)));panels.forEach(p=>p.hidden=p.dataset.reportPanel!==key);}
   tabs.forEach(b=>{if(b.dataset.ready!=="true"){b.dataset.ready="true";b.addEventListener("click",()=>select(b.dataset.reportTab))}});select(selected[index]||"transcript");
  });
 }
 wire();
 if(root.dataset.pending!=="true")return;
 let last=null;
 async function sync(){
  if(!root.isConnected)return;
  try{
   const endpoint="/api/v1/guest-interviews/"+root.dataset.reportSession;
   const r=await fetch(endpoint,{cache:"no-store"});if(!r.ok)throw Error("Review status unavailable");
   const state=await r.json();
   if(last!==state.reviewing||!state.waiting){
    const response=await fetch(location.href,{cache:"no-store"});if(!response.ok)throw Error("Report unavailable");
    const doc=new DOMParser().parseFromString(await response.text(),"text/html");
    const next=doc.querySelector(".ic-full-report");if(!next)throw Error("Report unavailable");
    next.querySelectorAll("script").forEach(el=>el.remove());
    const selected=[...root.querySelectorAll("[data-report-question]")].map(card=>card.querySelector('[data-report-tab][aria-pressed="true"]')?.dataset.reportTab);
    const scroll=window.scrollY;
    if(!window.ICPatchFeedback?.(root,next))throw Error("Report refresh unavailable");
    wire(selected);if(Math.abs(window.scrollY-scroll)>1)window.scrollTo(0,scroll);last=state.reviewing;
   }
   if(state.waiting)setTimeout(sync,2500);
  }catch{setTimeout(sync,4000)}
 }
 setTimeout(sync,1200);
})();
