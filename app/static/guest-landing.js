(() => {
 "use strict";
 const start=(signal)=>{
  const root=document.querySelector(".ic-landing");if(!root)return;
  const roleOptions=[...root.querySelectorAll("#ic-role-source option")];
  root.querySelectorAll("[data-ic-role-name]").forEach(a=>{
   const opt=roleOptions.find(o=>o.textContent.trim()===a.dataset.icRoleName);
   if(!opt?.value){a.hidden=true;return;}a.hidden=false;a.href="/guest/setup?role="+encodeURIComponent(opt.value);
  });
  const control=signal?{signal}:{};
  root.querySelectorAll('a[href="#example-feedback"]').forEach(a=>a.addEventListener("click",event=>{
   if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||event.button!==0)return;
   const heading=document.getElementById("feedback-heading"),section=document.getElementById("example-feedback");
   if(!heading||!section)return;
   event.preventDefault();if(location.hash!=="#example-feedback")history.pushState(history.state,"","#example-feedback");
   heading.focus({preventScroll:true});section.scrollIntoView({block:"start",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});
  },control));
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/guest-landing.js",start);
 if(!document.currentScript?.dataset.icModule&&!document.documentElement.hasAttribute("data-ic-loading"))start();
})();
