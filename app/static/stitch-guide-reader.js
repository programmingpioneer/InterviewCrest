(()=>{
 const root=document.getElementById("guide-reader");if(!root)return;
 const get=id=>document.getElementById(id),sidebar=get("guide-sidebar"),mobile=get("mobile-guide-toggle");
 const groups=[...root.querySelectorAll("[data-guide-slug]")],active=groups.find(g=>g.dataset.guideSlug===root.dataset.guide);
 sidebar.dataset.mobileOpen="false";
 function mobileOpen(open){sidebar.dataset.mobileOpen=String(open);mobile.setAttribute("aria-expanded",String(open));}
 mobile.addEventListener("click",()=>mobileOpen(sidebar.dataset.mobileOpen!=="true"));
 function expand(group,open){const button=group.querySelector(".topic-toggle"),panel=get(button.getAttribute("aria-controls"));button.setAttribute("aria-expanded",String(open));panel.hidden=!open;}
 groups.forEach(g=>g.querySelector(".topic-toggle").addEventListener("click",()=>{
   const open=g.querySelector(".topic-toggle").getAttribute("aria-expanded")!=="true";groups.forEach(other=>expand(other,other===g&&open));
 }));
 const search=get("guide-search");search.addEventListener("input",()=>{const q=search.value.toLowerCase().trim();let n=0;groups.forEach(g=>{g.hidden=!g.dataset.search.toLowerCase().includes(q);if(!g.hidden)n++});get("guide-search-empty").hidden=n>0});
 const sectionLinks=[...active.querySelectorAll('a[href^="#"]')];
 function mark(id){sectionLinks.forEach(link=>{if(link.dataset.section===id)link.setAttribute("aria-current","location");else link.removeAttribute("aria-current")});}
 sectionLinks.forEach(link=>link.addEventListener("click",()=>{mark(link.dataset.section);if(matchMedia("(max-width:1023px)").matches)mobileOpen(false);}));
 let queued=false;
 function update(){queued=false;let selected="overview";for(const link of sectionLinks){const section=get(link.dataset.section);if(section&&section.getBoundingClientRect().top<=132)selected=link.dataset.section;}mark(selected);}
 window.addEventListener("scroll",()=>{if(!queued){queued=true;requestAnimationFrame(update)}},{passive:true});update();
 const helper=get("helpful-guide"),counter=get("helpful-count"),helpStatus=get("helpful-status"),signin=get("helpful-signin");
 const endpoint="/api/v1/articles/"+encodeURIComponent(root.dataset.guide)+"/helpful";
 let vote=null,busy=false,version=0;
 function renderVote(data){vote=data;counter.textContent=String(data.count);helper.setAttribute("aria-pressed",String(data.helpful));helper.disabled=false;helper.removeAttribute("aria-busy");signin.hidden=true;}
 async function refreshVote(){
   if(busy||document.hidden)return;
   const own=++version;
   try{const r=await fetch(endpoint,{cache:"no-store",credentials:"same-origin"});if(!r.ok)throw Error();const d=await r.json();if(own===version&&!busy)renderVote(d);}
   catch{if(own===version){helper.disabled=true;helper.removeAttribute("aria-busy");counter.textContent="–";helpStatus.textContent="Helpful count unavailable. Refresh this page when your connection is restored.";}}
 }
 helper.addEventListener("click",async event=>{
   event.preventDefault();if(busy||!vote)return;
   if(!vote.authenticated){signin.hidden=false;helpStatus.textContent="Sign in to save your helpful reaction.";return;}
   busy=true;++version;helper.setAttribute("aria-busy","true");const scrollAtClick=scrollY;
   try{const r=await fetch(endpoint,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify({helpful:!vote.helpful})});if(r.status===401){signin.hidden=false;helpStatus.textContent="Sign in again to mark helpful.";return;}if(!r.ok)throw Error();renderVote(await r.json());helpStatus.textContent=vote.helpful?"Marked helpful.":"Helpful reaction removed.";
      if(Math.abs(scrollY-scrollAtClick)<160 && Math.abs(scrollY-scrollAtClick)>1)window.scrollTo({top:scrollAtClick,behavior:"instant"});
   }catch{helpStatus.textContent="Could not sync your reaction. Check your connection, then try again."}
   finally{busy=false;helper.removeAttribute("aria-busy");}
 });
 refreshVote();window.addEventListener("focus",refreshVote);document.addEventListener("visibilitychange",refreshVote);
 const voteTimer=setInterval(refreshVote,30000);window.addEventListener("pagehide",()=>clearInterval(voteTimer),{once:true});
 async function copy(value,label){try{await navigator.clipboard.writeText(value);label.textContent="Copied";window.ICNotify?.success("Copied","Copied to clipboard.");}catch{label.textContent="Copy unavailable";window.ICNotify?.error("Copy unavailable","Try again or select the text to copy.");}}
 get("copy-guide-link").addEventListener("click",()=>copy(location.origin+location.pathname,get("copy-guide-label")));
 get("copy-outline").addEventListener("click",()=>copy(get("guide-outline").textContent,get("copy-outline")));
 const outline=get("outline-checklist"),check=get("check-outline"),status=get("outline-status"),initial=status.textContent;
 check.addEventListener("click",()=>{outline.hidden=!outline.hidden;check.setAttribute("aria-expanded",String(!outline.hidden));status.textContent=outline.hidden?initial:"Review each point yourself; no automatic score is assigned."});
})();
