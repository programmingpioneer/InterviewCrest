(() => {
 "use strict";
 const root=document.getElementById("legal-center");if(!root)return;
 const get=id=>document.getElementById(id),topics=get("legal-topics"),toggle=get("legal-topic-toggle");
 const sectionIds=["privacy","terms","cookies","contact"];
 const anchors=[...root.querySelectorAll('a[href^="#"]')].filter(a=>get(a.hash.slice(1)));
 function group(id){return sectionIds.find(v=>id===v||id.startsWith(v+"-"))||"privacy";}
 function active(id){
  const section=group(id);
  for(const a of anchors){
   const target=a.hash.slice(1),on=target===id||target===section;
   a.dataset.legalActive=String(on);
   if(on)a.setAttribute("aria-current","location");else a.removeAttribute("aria-current");
  }
 }
 let queued=false;
 function follow(){
  queued=false;let chosen="privacy";const top=document.querySelector("header[data-shared-navbar]")?.getBoundingClientRect().height||76;
  for(const id of [...new Set(anchors.map(a=>a.hash.slice(1)))].sort((a,b)=>get(a).getBoundingClientRect().top-get(b).getBoundingClientRect().top)){
   if(get(id).getBoundingClientRect().top<=top+48)chosen=id;
  }
  active(chosen);
 }
 toggle.hidden=false;topics.dataset.collapsed="true";
 toggle.addEventListener("click",()=>{
  const open=toggle.getAttribute("aria-expanded")!=="true";
  toggle.setAttribute("aria-expanded",String(open));topics.dataset.collapsed=String(!open);
 });
 for(const a of anchors)a.addEventListener("click",()=>{
  active(a.hash.slice(1));
  if(a.closest("#legal-topics")&&matchMedia("(max-width:900px)").matches){topics.dataset.collapsed="true";toggle.setAttribute("aria-expanded","false");}
 });
 addEventListener("scroll",()=>{if(!queued){queued=true;requestAnimationFrame(follow)}},{passive:true});
 const initial=location.hash.slice(1)||root.dataset.legalRoute;
 active(get(initial)?initial:"privacy");
 // Preserve explicit deep links; the privacy entry starts at the source's title.
 if(initial!=="privacy"||location.hash){
  Promise.resolve(document.fonts?.ready).then(()=>requestAnimationFrame(()=>{const target=get(initial);if(target)target.scrollIntoView({block:"start",behavior:"instant"});}));
 }
 const form=get("contact-support-form"),send=get("contact-send"),err=get("contact-error"),success=get("contact-success-banner"),copy=get("contact-success-text");
 let busy=false,key=null;
 const newKey=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");
 send.disabled=false;
 form.addEventListener("input",()=>{if(!busy){key=null;success.hidden=true;err.hidden=true;}});
 form.addEventListener("submit",async event=>{
  event.preventDefault();if(busy||!form.reportValidity())return;
  busy=true;key ||= newKey();send.disabled=true;send.setAttribute("aria-busy","true");success.hidden=true;err.hidden=true;
  const data=Object.fromEntries(new FormData(form)),label=send.querySelector("span"),fields=[...form.querySelectorAll("input,select,textarea")];fields.forEach(el=>el.disabled=true);label.textContent="Saving...";
  try{
   const r=await fetch("/api/v1/support/tickets",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify({...data,request_key:key})});
   if(!r.ok){if(r.status===409)key=null;throw Error(r.status===429?"Too many requests. Wait and try again.":r.status===422?"Check your name, email, topic and message.":"Could not save the request. Please try again.");}
   const result=await r.json();if(result.status!=="saved"||!/^IC-[0-9A-F]{32}$/.test(result.ticket_id))throw Error("Could not confirm the saved request. Try again.");
   copy.textContent="Request saved ("+result.ticket_id+"). Keep this ticket reference. No automatic email confirmation was sent.";
   success.hidden=false;form.reset();key=null;
  }catch(e){err.textContent=e.message||"Request could not be saved. Try again.";err.hidden=false;}
  finally{fields.forEach(el=>el.disabled=false);busy=false;send.disabled=false;send.removeAttribute("aria-busy");label.textContent="Submit Request";}
 });
})();
