(() => {
 const start = (signal) => {
"use strict";
const search=document.getElementById("search");
const category=document.getElementById("category");
const level=document.getElementById("guide-level");
const clear=document.getElementById("clear-guides");
const guides=[...document.querySelectorAll(".guide-list article")];
function filter(){
 const query=search.value.trim().toLowerCase();
 let count=0;
 for(const guide of guides){
  const match=(category.value==="all"||guide.dataset.category===category.value)&&(level.value==="all"||guide.dataset.level==="all"||guide.dataset.level===level.value)&&guide.textContent.toLowerCase().includes(query);
  guide.hidden=!match;
  if(match)count++;
 }
 document.getElementById("guide-count").textContent=count+(count===1?" guide available":" guides available");
 document.getElementById("guide-empty").hidden=count!==0;
}
search.addEventListener("input",filter);
category.addEventListener("change",filter);
level.addEventListener("change",filter);
clear.addEventListener("click",()=>{search.value="";category.value="all";level.value="all";filter();search.focus();});
filter();

function openGuide(){
 const target=document.getElementById(location.hash.slice(1));
 const guide=target?.closest(".guide-list article");
 if(!guide)return;
 search.value="";category.value="all";level.value="all";filter();
 guide.querySelector("details").open=true;
 target.focus({preventScroll:true});target.scrollIntoView({block:"start"});
}
window.addEventListener("hashchange",openGuide,{signal});
openGuide();
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/learning.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
