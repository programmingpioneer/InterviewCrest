(() => {
 const start = (signal) => {

"use strict";
const search=document.querySelector("#hub-search"),group=document.querySelector("#hub-group"),clear=document.querySelector("#hub-clear");
if(!search||!group)return;
const cards=[...document.querySelectorAll(".hub-card")];
const lessons=[...document.querySelectorAll(".lesson-group")];
const index=document.querySelector(".lesson-index");
const chips=document.querySelector(".saved-category-chips");
const groupButtons=chips?[...group.options].map(option=>{
 const button=document.createElement("button");
 button.type="button";
 button.textContent=option.value==="all"?"All ("+cards.length+")":option.textContent;
 button.dataset.group=option.value;
 button.addEventListener("click",()=>{group.value=option.value;filter();});
 chips.append(button);
 return button;
}):[];
if(chips&&groupButtons.length>1){
 chips.hidden=false;
 group.closest("label").hidden=true;
}
function filter(){
 const q=search.value.trim().toLowerCase();let count=0;
 for(const card of cards){
  const match=(group.value==="all"||group.value===card.dataset.group)&&(card.textContent+" "+(card.dataset.search||"")).toLowerCase().includes(q);
  card.hidden=!match;if(match)count++;
 }
 let topics=0;
 for(const section of lessons){
  const categoryMatches=section.querySelector("h3").textContent.toLowerCase().includes(q);
  const groupMatches=group.value==="all"||group.value===section.dataset.group;
  let visible=0;
  for(const card of section.querySelectorAll(".topic-card")){
   card.hidden=!(groupMatches&&(categoryMatches||(card.textContent+" "+(card.dataset.search||"")).toLowerCase().includes(q)));
   if(!card.hidden)visible++;
  }
  section.hidden=visible===0;
  topics+=visible;
 }
 if (!index) {
  for(const button of groupButtons)button.setAttribute("aria-pressed",String(button.dataset.group===group.value));
  document.querySelector("#hub-count").textContent=count+(count===1?" saved topic":" saved topics");
  document.querySelector("#hub-empty").hidden=count!==0;
  return;
 }
 index.hidden=!q||topics===0;
 document.querySelector(".hub-featured").hidden=!!q||group.value!=="all";
 document.querySelector("#hub-count").textContent=count+(count===1?" category":" categories")+" · "+topics+(topics===1?" guide":" guides");
 document.querySelector("#hub-empty").hidden=count!==0||topics!==0;
}
search.addEventListener("input",filter);window.addEventListener("pageshow",filter,{signal});group.addEventListener("change",filter);
clear.addEventListener("click",()=>{search.value="";group.value="all";filter();search.focus();});
filter();

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/learning-hub.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
