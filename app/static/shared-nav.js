(() => {
 "use strict";
 if(window.ICSharedNav)return;window.ICSharedNav=true;
 const root=()=>document.querySelector("[data-shared-navbar]");
 const menu=()=>root()?.querySelector("#ic-shared-menu");
 const toggle=()=>root()?.querySelector("#ic-shared-toggle");
 function setOpen(open,focus=false){
  const m=menu(),t=toggle(),h=root();if(!m||!t||!h)return;
  m.hidden=!open;t.setAttribute("aria-expanded",String(open));t.setAttribute("aria-label",open?"Close menu":"Open menu");
  h.dataset.mobileOpen=String(open);
  const backdrop=h.querySelector(".ic-mobile-menu-backdrop");if(backdrop)backdrop.hidden=!open;
  if(focus)t.focus();
 }
 function close(focus=false){setOpen(false,focus)}
 document.addEventListener("click",event=>{
  const t=event.target.closest("#ic-shared-toggle");
  if(t){const m=menu();if(m)setOpen(m.hidden);return;}
   if(event.target.closest(".ic-mobile-menu-backdrop")||event.target.closest("[data-account-toggle]")){close();return;}
  const link=event.target.closest("[data-shared-navbar] a[href]");
  if(link){
   const stage=document.querySelector(".call-stage[data-call-state=active]");
   if(stage&&!document.getElementById("answer")?.value.trim()&&!confirm("Leave this live interview? Your saved answers will be preserved.")){event.preventDefault();return;}
   close();
  }else if(!event.target.closest("[data-shared-navbar]"))close();
 });
 document.addEventListener("keydown",event=>{if(event.key==="Escape"&&menu()&&!menu().hidden){event.preventDefault();close(true);}});
 document.addEventListener("focusin",event=>{const m=menu();if(m&&!m.hidden&&!root()?.contains(event.target))close();});
 function updateCurrent(){for(const a of root()?.querySelectorAll('nav a[href],#ic-shared-menu a[href]')||[]){if((a.pathname===location.pathname&&a.hash===location.hash)||(a.pathname==="/articles"&&!a.hash&&location.pathname.startsWith("/articles/")))a.setAttribute("aria-current",a.hash?"location":"page");else a.removeAttribute("aria-current");}}
 function preserveReportIntent(){
  const id=document.getElementById("guest-score")?.dataset.session||"";
  if(!/^[0-9a-f]{32}$/.test(id))return;
  const reportLogin="/login?"+new URLSearchParams({view:"guest-report",id});
  for(const a of root()?.querySelectorAll("[data-ic-session-link]")||[])a.href=reportLogin;
 }
 document.addEventListener("DOMContentLoaded",()=>{preserveReportIntent();updateCurrent();});
 window.addEventListener("ic:public-mounted",()=>{close();fixHash();updateCurrent();});
 const mobile=matchMedia("(max-width:1023px)");
 mobile.addEventListener("change",()=>{close();fixHash();});
 function fixHash(){
  if(location.pathname!=="/")return;
  if(/^#(?:(?:desktop|mobile)-)?(?:faq|sample-questions)$/.test(location.hash)){location.replace("/help#faq-list");return;}
  const m=location.hash.match(/^#(desktop|mobile)-(top|choose-role|how-it-works|example-feedback|articles|sample-questions|faq)$/);
  if(!m)return;const canonical=document.getElementById(m[2]);if(canonical){history.replaceState(history.state,"","#"+m[2]);requestAnimationFrame(()=>canonical.scrollIntoView());return;}const mode=mobile.matches?"mobile":"desktop";
  if(m[1]!==mode){const hash="#"+mode+"-"+m[2];history.replaceState(history.state,"",hash);requestAnimationFrame(()=>document.querySelector(hash)?.scrollIntoView());}
 }
 window.addEventListener("hashchange",()=>{fixHash();updateCurrent();});
 document.addEventListener("DOMContentLoaded",fixHash);
 const registry=window.ICPageInitializers ||= new Map();registry.set("/v2-static/shared-nav.js",()=>{close();fixHash();updateCurrent();});
})();
/* Navigation feedback only for actual same-origin page transitions. */
(() => {
 if(window.ICLoadingFeedback||window.ICStitchLoading)return;window.ICLoadingFeedback=true;
 let timer,reset;
 const clear=()=>{clearTimeout(timer);clearTimeout(reset);document.querySelector(".ic-nav-progress")?.remove()};
 document.addEventListener("click",event=>{
  if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
  const a=event.target.closest("a[href]");if(!a||a.target||a.download)return;
  let url;try{url=new URL(a.href,location.href)}catch{return}
  if(url.origin!==location.origin||url.pathname===location.pathname&&url.search===location.search)return;
  if(document.querySelector(".call-stage[data-saving=true]"))return;
  clear();timer=setTimeout(()=>{if(event.defaultPrevented&&!document.documentElement.hasAttribute("data-ic-loading"))return;const bar=document.createElement("div");bar.className="ic-nav-progress";bar.setAttribute("role","status");bar.setAttribute("aria-label","Loading page");document.body.append(bar);reset=setTimeout(clear,12000)},150)
 });
 addEventListener("pageshow",clear);addEventListener("pagehide",clear);
 new MutationObserver(()=>{if(!document.documentElement.hasAttribute("data-ic-loading"))clear()}).observe(document.documentElement,{attributes:true,attributeFilter:["data-ic-loading"]});
})();
/* Verified account disclosure; profile identity is never stored in browser caches. */
(() => {
 "use strict";
 if(window.ICAccountDisclosure)return;window.ICAccountDisclosure=true;
 const root=()=>document.querySelector("[data-shared-navbar]");
 let identity=null,accountState=root()?.dataset.accountState==="guest"?"guest":"pending",requestId=0,lastCheck=0,inflight=null;
 // The photo is document-memory only. One authenticated, session-scoped fetch
 // serves the navbar, popover and owner profile; nothing is persisted.
 let avatarJob=null,avatarObject=null,avatarSource=null,avatarGeneration=0;
 const avatarPattern=/^\/api\/v1\/auth\/workspace-image\/avatar\?scope=[0-9a-f]{32}$/;
 function clearPhoto(){
   avatarGeneration++;avatarJob?.abort();avatarJob=null;avatarSource=null;
   if(avatarObject){URL.revokeObjectURL(avatarObject);avatarObject=null;}
   for(const slot of document.querySelectorAll("[data-account-toggle],[data-account-portrait],[data-private-avatar-url]")){
     slot.querySelector("img")?.remove();delete slot.dataset.privateAvatarReady;
   }
 }
 function putPhoto(slot,portrait=false){
   if(!avatarObject||!slot||slot.querySelector("img")?.src===avatarObject)return;
   const own=avatarGeneration,picture=new Image();
   picture.alt=portrait?"Profile photo":"";picture.className="ic-account-photo";
   picture.onload=()=>{if(own===avatarGeneration&&slot.isConnected&&picture.src===avatarObject)slot.dataset.privateAvatarReady="true"};
   picture.onerror=()=>{if(own===avatarGeneration){clearPhoto();}};
   picture.src=avatarObject;slot.append(picture);
   if(picture.complete&&picture.naturalWidth)slot.dataset.privateAvatarReady="true";
 }
 function showPhoto(){
   if(accountState!=="authenticated"||!identity||avatarSource!==identity.avatar||!avatarObject)return;
   for(const box of boxes()){putPhoto(box.querySelector("[data-account-toggle]"));putPhoto(box.querySelector("[data-account-portrait]"));}
   for(const slot of document.querySelectorAll("[data-private-avatar-url]"))if(slot.dataset.privateAvatarUrl===identity.avatar&&slot.dataset.privateAvatarPresent==="true")putPhoto(slot,true);
 }
 async function preparePhoto(){
   const src=identity?.avatar;
   if(!src||!avatarPattern.test(src)){if(avatarSource)clearPhoto();return;}
   if(avatarSource===src){showPhoto();return}
   clearPhoto();avatarSource=src;
   const own=avatarGeneration,abort=new AbortController();avatarJob=abort;
   const timeout=setTimeout(()=>abort.abort(),12000);
   try {
     const response=await fetch(src,{credentials:"same-origin",cache:"no-store",signal:abort.signal});
     if(!response.ok||response.headers.get("Content-Type")?.split(";")[0]!=="image/webp")throw Error("Photo unavailable");
     const blob=await response.blob();
     if(own!==avatarGeneration||identity?.avatar!==src)return;
     if(!blob.size||blob.size>512*1024||abort.signal.aborted)throw Error("Photo unavailable");
     avatarObject=URL.createObjectURL(blob);showPhoto();
   }catch{if(own===avatarGeneration){avatarSource=null;}}
   finally{clearTimeout(timeout);if(avatarJob===abort)avatarJob=null;}
 }
 let authNotice=null;
 try{authNotice=new BroadcastChannel("ic:auth-state");authNotice.onmessage=event=>{if(event.data!=="changed")return;identity=null;accountState="pending";clearPhoto();render();if(document.querySelector("[data-private-avatar-url]"))location.reload();else refresh();}}catch{}
 window.ICAuthStateChanged=()=>{try{authNotice?.postMessage("changed")}catch{}};
 const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el};
 const iconNames={home:"house",user:"user-round",history:"history",progress:"chart-line",settings:"settings",logout:"log-out",menu:"menu",studio:"mic",features:"layers",roles:"briefcase-business",feedback:"chart-line",articles:"book-open",help:"life-buoy",how:"list-checks",login:"user-round",practice:"play",tune:"tune",chevron:"chevron-right"};
 const accountLinks=[["My Profile","/profile/me","user","Profile"],["Interview History","/guest/history","history","History"],["Settings","/settings","settings","Settings"]];
 const publicPaths=new Set(["/","/features","/role-tracks","/feedback","/how-it-works","/articles","/help","/about","/contact","/privacy","/terms","/cookies","/interview/permissions","/interview/devices","/profile","/guest/history","/my-progress","/settings"]);
 const mobileEligible=()=>publicPaths.has(location.pathname)||location.pathname.startsWith("/articles/")||location.pathname==="/profile/me"||location.pathname.startsWith("/u/")||document.body.dataset.stitchExact==="home";
 function icon(name){
  const ns="http://www.w3.org/2000/svg",el=document.createElementNS(ns,"svg"),use=document.createElementNS(ns,"use");
  el.setAttribute("viewBox","0 0 24 24");el.setAttribute("aria-hidden","true");el.dataset.icIcon=iconNames[name];
  if(name==="home"){
   const path=document.createElementNS(ns,"path");path.setAttribute("d","m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z");path.setAttribute("fill","none");path.setAttribute("stroke","currentColor");path.setAttribute("stroke-width","2");path.setAttribute("stroke-linecap","round");path.setAttribute("stroke-linejoin","round");el.append(path)
  }else if(name==="tune"){
   for(const d of ["M4 6h10m4 0h2M4 12h2m4 0h10M4 18h10m4 0h2","M14 4v4M6 10v4M14 16v4"]){const path=document.createElementNS(ns,"path");path.setAttribute("d",d);el.append(path)}
  }else{use.setAttribute("href","/v2-static/ic-lucide-icons.svg?v=20261225-1#"+iconNames[name]);el.append(use)}
  return el
 }
 function initials(name){return name.trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]?.toUpperCase()||"").join("").slice(0,4)||"IC"}
 const boxes=()=>[...root()?.querySelectorAll(".ic-account-disclosure")||[]];
 function close(box,focus=false){const t=box.querySelector("[data-account-toggle]"),p=box.querySelector(".ic-account-menu");p.hidden=true;t.setAttribute("aria-expanded","false");box.icSummaryAbort?.abort();if(focus)t.focus()}
 function closeAll(except){for(const box of boxes())if(box!==except)close(box)}
 function updateActive(){for(const a of document.querySelectorAll("[data-shared-navbar] .ic-account-menu a,.ic-mobile-bottom a")){if(a.pathname===location.pathname)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")}}
 async function signOut(button,status){
  const active=document.querySelector(".call-stage[data-call-state=active]");
  if(active&&!confirm("Sign out and leave this interview? Saved answers will be preserved."))return;
  if(button.disabled)return;button.disabled=true;status.textContent="Signing out...";
  try{const r=await fetch("/api/v1/auth/logout",{method:"POST",credentials:"same-origin",cache:"no-store"});if(!r.ok)throw Error();++requestId;inflight?.abort();identity=null;accountState="guest";render();window.ICNotify?.next("success","Signed out","Your saved interviews remain in your account.");window.ICAuthStateChanged?.();location.replace("/login")}
  catch{status.textContent="Sign out could not be completed. Check your connection and retry; refresh to verify your account status.";button.disabled=false}
 }
 function create(anchor,id){
  const box=make("div","ic-account-disclosure");
  const toggle=make("button","ic-account-avatar");toggle.type="button";toggle.dataset.accountToggle="true";toggle.setAttribute("aria-label","Open account menu");toggle.setAttribute("aria-controls",id);toggle.setAttribute("aria-expanded","false");
  const panel=make("div","ic-account-menu");panel.id=id;panel.hidden=true;
  // Source Stitch popover: identity row, three-column snapshot, compact
  // destination links and bordered pill footer. Only DOM text for user data.
  const heading=make("div","ic-account-menu-identity"),portrait=make("span","ic-popover-portrait"),details=make("div","ic-popover-identity-text"),name=make("strong"),email=make("span");
  portrait.dataset.accountPortrait="";portrait.setAttribute("aria-hidden","true");name.dataset.accountName="";email.dataset.accountEmail="";details.append(name,email);heading.append(portrait,details);
  if(document.querySelector('script[src*="ic-guided-tour.js"]')){
   const tour=make("button","ic-account-tour");tour.type="button";tour.setAttribute("aria-label","Start Tour");
   const tourChip=make("span","ic-account-tour-chip");tourChip.append(icon("practice"),make("span","","Start Tour"));tour.append(tourChip);
   tour.addEventListener("click",()=>{close(box,true);window.ICGuidedTour?.replayFromMenu(toggle);});
   heading.append(tour);
  }

  const snapshot=make("div","ic-popover-snapshot");snapshot.dataset.accountSnapshot="";snapshot.setAttribute("aria-label","Practice snapshot");
  const values={};
  for(const [key,label,description] of [["latest","Latest","Latest assessed reference coverage"],["growth","Growth","Change in percentage points over matching completed plans"],["runs","Runs","Saved interview sessions"]]){
   const cell=make("div","ic-popover-stat"),caption=make("span","ic-popover-caption",label),value=make("strong","ic-popover-value","N/A");
   value.dataset.metric=key;value.setAttribute("aria-label",description+": not loaded");cell.title=description;cell.append(caption,value);snapshot.append(cell);values[key]=value
  }
  const summaryStatus=make("p","ic-popover-summary-status");summaryStatus.setAttribute("role","status");summaryStatus.hidden=true;
  const retry=make("button","ic-popover-retry","Retry stats");retry.type="button";retry.hidden=true;
  const links=make("nav","ic-account-menu-links");links.setAttribute("aria-label","Account");
  const specs=[["My Profile","/profile/me","user","handle"],["Settings","/settings","settings","chevron"],["Interview History","/guest/history","history","runs"],["Configure New Session","/guest/setup","tune","chevron"]];
  let handleBadge,runBadge;
  for(const [label,path,symbol,trailing] of specs){
   const a=make("a","ic-account-menu-item");a.href=path;const row=make("span","ic-popover-link-label");row.append(icon(symbol),make("span","",label));a.append(row);
   if(trailing==="handle"){handleBadge=make("span","ic-popover-handle","Private");handleBadge.dataset.accountHandle="";a.append(handleBadge)}
   else if(trailing==="runs"){runBadge=make("span","ic-popover-count","—");runBadge.dataset.accountRuns="";a.append(runBadge)}
   else{const arrow=icon("chevron");arrow.classList.add("ic-popover-chevron");a.append(arrow)}
   links.append(a)
  }
  const footer=make("div","ic-account-menu-footer"),out=make("button","ic-account-menu-item ic-account-signout");out.type="button";out.append(icon("logout"),make("span","","Sign Out"));
  const status=make("p","ic-account-menu-status");status.setAttribute("role","status");out.addEventListener("click",()=>signOut(out,status));footer.append(out,status);panel.append(heading,snapshot,summaryStatus,retry,links,footer);box.append(toggle,panel);const practice=anchor.parentElement.querySelector(":scope > [data-public-practice]");(practice||anchor).after(box);
  function setMetric(key,text,description){values[key].textContent=text;values[key].setAttribute("aria-label",description)}
  async function loadSummary(){
   box.icSummaryAbort?.abort();const own=new AbortController();box.icSummaryAbort=own;const who=identity?.email;
   snapshot.dataset.loading="true";snapshot.setAttribute("aria-busy","true");summaryStatus.hidden=true;retry.hidden=true;handleBadge.textContent="Private";runBadge.textContent="—";
   for(const k of Object.keys(values))setMetric(k,"—","Loading "+k);
   const timeout=setTimeout(()=>own.abort("timeout"),8000);
   try{
    const r=await fetch("/api/v1/auth/navbar-summary",{credentials:"same-origin",cache:"no-store",signal:own.signal});
    if(r.status===401){closeAll();refresh();return}
    if(!r.ok)throw Error("Summary unavailable");
    const d=await r.json();
    if(box.icSummaryAbort!==own||own.signal.aborted||panel.hidden||identity?.email!==who)return;
    if(!Number.isInteger(d.runs)||d.runs<0||!(d.latest===null||Number.isInteger(d.latest)&&d.latest>=0&&d.latest<=100)||!(d.growth===null||Number.isInteger(d.growth)&&Math.abs(d.growth)<=100))throw Error("Invalid stats");
    const latest=d.latest===null?"N/A":d.latest+"/100",growth=d.growth===null?"N/A":(d.growth>0?"+":"")+d.growth+" pts";
    setMetric("latest",latest,"Latest reference coverage: "+latest);setMetric("growth",growth,"Comparable score growth: "+growth);setMetric("runs",String(d.runs),"Saved interview sessions: "+d.runs);
    handleBadge.textContent=typeof d.handle==="string"&&d.handle?"@"+d.handle:"No handle";handleBadge.title=handleBadge.textContent;runBadge.textContent=String(d.runs);
   }catch{
    if(box.icSummaryAbort===own&&!panel.hidden&&(!own.signal.aborted||own.signal.reason==="timeout")){
     for(const k of Object.keys(values))setMetric(k,"N/A","Unavailable "+k);
     summaryStatus.textContent="Practice stats unavailable.";summaryStatus.hidden=false;retry.hidden=false;
    }
   }finally{clearTimeout(timeout);if(box.icSummaryAbort===own){delete snapshot.dataset.loading;snapshot.removeAttribute("aria-busy")}}
  }
  retry.addEventListener("click",()=>{toggle.focus();loadSummary()});
  function open(focus=false){closeAll(box);const hamburger=root()?.querySelector("#ic-shared-menu");if(hamburger){hamburger.hidden=true;root()?.querySelector("#ic-shared-toggle")?.setAttribute("aria-expanded","false")};panel.hidden=false;toggle.setAttribute("aria-expanded","true");loadSummary();if(focus)panel.querySelector("a")?.focus()}
  toggle.addEventListener("click",()=>panel.hidden?open():close(box));
  toggle.addEventListener("keydown",event=>{if(event.key==="ArrowDown"){event.preventDefault();open(true)}});
  box.addEventListener("keydown",event=>{if(event.key==="Escape"&&!panel.hidden){event.preventDefault();close(box,true)}});
  box.addEventListener("focusout",event=>{if(event.relatedTarget&&!box.contains(event.relatedTarget))close(box)});
  box.addEventListener("click",event=>{if(event.target.closest("a[href]")&&!event.defaultPrevented)close(box)});
  return box
 }
 function renderMobileMenu(header){
  if(!mobileEligible())return;
  let panel=header.querySelector("#ic-shared-menu");
  if(!panel&&document.body.dataset.stitchExact==="home"){
   const nav=header.querySelector('nav[aria-label="Primary navigation"]'),actions=header.querySelector(".ic-exact-account-actions");
   if(!nav||!actions)return;
   const button=make("button","ic-mobile-hamburger");button.type="button";button.id="ic-shared-toggle";
   button.setAttribute("aria-controls","ic-shared-menu");button.setAttribute("aria-expanded","false");button.setAttribute("aria-label","Toggle menu");button.append(icon("menu"));actions.append(button);
   panel=make("nav","ic-mobile-menu");panel.id="ic-shared-menu";panel.hidden=true;panel.setAttribute("aria-label","Website menu");
   for(const a of nav.querySelectorAll("a[href]")){const link=make("a","ic-mobile-menu-link",a.textContent.trim());link.href=a.getAttribute("href");if(a.hasAttribute("aria-current"))link.setAttribute("aria-current",a.getAttribute("aria-current"));panel.append(link)}
   const login=make("a","ic-mobile-menu-link","Sign In");login.href="/login";login.dataset.icSessionLink="";panel.append(login);
   header.append(panel);header.dataset.mobileMenuReady="true";
  }
  if(!panel)return;
  panel.classList.add("ic-mobile-menu");
  if(!header.querySelector(".ic-mobile-menu-backdrop")){
   const backdrop=make("div","ic-mobile-menu-backdrop");backdrop.hidden=true;backdrop.setAttribute("aria-hidden","true");panel.parentElement.append(backdrop);
  }
  if(!panel.querySelector(".ic-mobile-menu-title"))panel.prepend(make("p","ic-mobile-menu-title","Menu"));
  const t=header.querySelector("#ic-shared-toggle");
  if(t&&!t.querySelector(".ic-mobile-close-icon")){
   const ns="http://www.w3.org/2000/svg",x=document.createElementNS(ns,"svg"),path=document.createElementNS(ns,"path");
   x.setAttribute("viewBox","0 0 24 24");x.setAttribute("aria-hidden","true");x.classList.add("ic-mobile-close-icon");path.setAttribute("d","M6 6l12 12M18 6L6 18");path.setAttribute("fill","none");path.setAttribute("stroke","currentColor");path.setAttribute("stroke-width","2");path.setAttribute("stroke-linecap","round");x.append(path);t.append(x);
   t.setAttribute("aria-label","Open menu");
  }
  if(!panel.hasAttribute("aria-label"))panel.setAttribute("aria-label","Website menu");
  if(!panel.querySelector("[data-mobile-practice]")){
   const a=make("a","ic-mobile-menu-link ic-mobile-practice","Start Practice");a.href="/guest/setup";a.dataset.mobilePractice="";panel.append(a)
  }
  const symbols={"/":"home","/features":"features","/#roles":"roles","/role-tracks":"roles","/#feedback":"feedback","/feedback":"feedback","/articles":"articles","/help":"help","/how-it-works":"how","/login":"login","/guest/setup":"practice"};
  for(const a of panel.querySelectorAll("a")){
   a.classList.add("ic-mobile-menu-link");
   if(a.dataset.mobileIcon)continue;
   const url=new URL(a.href,location.href),key=url.pathname+url.hash,symbol=a.textContent.trim()==="Studio"?"studio":symbols[key]||symbols[url.pathname]||"features";
   const label=a.textContent.trim();const chevron=icon("chevron");chevron.classList.add("ic-mobile-menu-chevron");a.replaceChildren(icon(symbol),make("span","ic-mobile-menu-label",label),chevron);a.dataset.mobileIcon="true"
  }
 }
 function renderBottom(){
  let nav=document.querySelector(".ic-mobile-bottom");
  const eligible=mobileEligible()&&accountState==="authenticated"&&identity;
  if(!eligible){nav?.remove();delete document.body.dataset.icBottomNav;return}
  if(!nav){
   nav=make("nav","ic-mobile-bottom");nav.setAttribute("aria-label","Mobile account navigation");
   for(const [label,path,symbol,short] of accountLinks){
    const link=make("a","ic-mobile-bottom-link");link.href=path;link.setAttribute("aria-label",label);link.append(icon(symbol),make("span","",short));nav.append(link)
   }
   document.body.append(nav)
  }
  document.body.dataset.icBottomNav="true";
 }
 function render(){
  const header=root();if(!header)return;
  header.dataset.accountState=accountState;
  renderMobileMenu(header);renderBottom();
  // Never render guest controls until the server explicitly confirms guest state.
  for(const a of header.querySelectorAll('[data-ic-session-link], [data-shared-nav-link][href="/guest/setup"]'))a.hidden=accountState!=="guest";
  for(const el of header.querySelectorAll("[data-account-checking]"))el.hidden=accountState!=="pending";
  for(const el of header.querySelectorAll("[data-account-retry]"))el.hidden=accountState!=="unavailable";
  if(accountState!=="authenticated"||!identity){clearPhoto();boxes().forEach(b=>{b.icSummaryAbort?.abort();b.remove()});return}
  for(const [selector,id] of [[".ic-shared-desktop [data-ic-session-link]","ic-account-desktop"],[".ic-shared-mobile .ic-mobile-actions [data-ic-session-link]","ic-account-mobile"]]){
    const anchor=header.querySelector(selector);if(!anchor)continue;
    let box=header.querySelector("#"+id)?.closest(".ic-account-disclosure");if(!box)box=create(anchor,id);
    const button=box.querySelector("[data-account-toggle]"),portrait=box.querySelector("[data-account-portrait]");
    for(const slot of [button,portrait]){
      let fallback=slot.querySelector("[data-account-initials]");
      if(!fallback){fallback=make("span","","");fallback.dataset.accountInitials="";slot.prepend(fallback);}
      fallback.textContent=initials(identity.name);
      if(!identity.avatar){slot.querySelector("img")?.remove();delete slot.dataset.privateAvatarReady;}
    }
    box.querySelector("[data-account-name]").textContent=identity.name;
    box.querySelector("[data-account-email]").textContent=identity.email;
  }
  updateActive();preparePhoto();
 }
 async function refresh(){
  const id=++requestId;lastCheck=Date.now();inflight?.abort();
  const own=new AbortController();inflight=own;
  if(accountState==="unavailable"){accountState="pending";render()}
  const timeout=setTimeout(()=>own.abort(),8000);
  try{
    const r=await fetch("/api/v1/auth/navbar",{credentials:"same-origin",cache:"no-store",signal:own.signal});
    if(!r.ok)throw Error("Account status unavailable");
    const data=await r.json();
    if(id!==requestId)return;
    if(data.authenticated===true&&typeof data.name==="string"&&typeof data.email==="string"){
      const avatar=data.has_avatar===true&&typeof data.avatar_url==="string"&&avatarPattern.test(data.avatar_url)?data.avatar_url:"";
      if(identity&&(identity.email!==data.email||identity.avatar!==avatar)){
        const ownerChanged=identity.email!==data.email;
        closeAll();clearPhoto();
        if(ownerChanged&&document.querySelector("[data-private-avatar-url]")){location.reload();return;}
      }
      identity={name:data.name,email:data.email,avatar};accountState="authenticated";
    }
    else if(data.authenticated===false){identity=null;accountState="guest";clearPhoto();if(document.querySelector("[data-private-avatar-url]")){location.reload();return;}}
    else throw Error("Invalid account status");
    render()
  }catch{if(id===requestId){identity=null;accountState="unavailable";render()}}
  finally{clearTimeout(timeout);if(inflight===own)inflight=null}
 }
 document.addEventListener("click",e=>{if(e.target.closest("[data-account-retry]"))refresh();if(!e.target.closest(".ic-account-disclosure"))closeAll()});
 document.addEventListener("keydown",e=>{if(e.key!=="Escape")return;const active=boxes().find(b=>!b.querySelector(".ic-account-menu").hidden);if(active){e.preventDefault();close(active,true)}});
 matchMedia("(max-width:1023px)").addEventListener("change",()=>closeAll());
 window.addEventListener("ic:public-mounted",()=>{closeAll();render();if(!inflight&&Date.now()-lastCheck>15000)refresh()});
 window.addEventListener("ic:account-profile-updated",()=>{clearPhoto();refresh()});
 window.addEventListener("pagehide",()=>{++requestId;inflight?.abort();identity=null;accountState="pending";clearPhoto();render()});
 window.addEventListener("pageshow",e=>{if(e.persisted&&document.querySelector("[data-private-avatar-url]")){location.reload();return}if(e.persisted||(!inflight&&Date.now()-lastCheck>15000))refresh()});
 document.addEventListener("visibilitychange",()=>{if(!document.hidden&&!inflight&&Date.now()-lastCheck>15000)refresh()});
 render();
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",refresh,{once:true});else refresh();
})();
