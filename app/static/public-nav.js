(() => {
 const start = (signal) => {

"use strict";
const nav=document.querySelector("#public-nav"),toggle=document.querySelector("#public-menu-toggle");
if(!nav||!toggle)return;
for(const link of nav.querySelectorAll("a[href]")){
  const publicTrack=(location.pathname.startsWith("/v2-static/public-tracks/")||location.pathname.startsWith("/v2-static/public-guides/"));
  if(link.pathname===location.pathname||(publicTrack&&link.pathname==="/learning-introduction"))link.setAttribute("aria-current","page");
  else link.removeAttribute("aria-current");
}

for(const roleEntry of document.querySelectorAll('[data-role-entry]')){
 roleEntry.addEventListener('click',async event=>{
  if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  if(roleEntry.getAttribute('aria-busy')==='true')return;
  roleEntry.setAttribute('aria-busy','true');
  try{
   const response=await fetch('/api/v1/auth/me',{credentials:'same-origin',cache:'no-store',signal});
   if(!signal.aborted)location.assign(response.ok?'/role-interview':'/login?view=role');
  }catch{if(!signal.aborted)location.assign('/role-interview');}
  finally{roleEntry.removeAttribute('aria-busy');}
 },{signal});
}
const mobile=matchMedia("(max-width:1120px)");
function update(open){nav.hidden=mobile.matches&&!open;toggle.setAttribute("aria-expanded",String(mobile.matches&&open));}
function sync(){toggle.hidden=!mobile.matches;update(false);}
toggle.addEventListener("click",()=>update(nav.hidden),{signal});
document.addEventListener("keydown",event=>{if(event.key==="Escape"&&mobile.matches&&!nav.hidden){update(false);toggle.focus();}},{signal});
mobile.addEventListener("change",sync,{signal});sync();

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/public-nav.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
