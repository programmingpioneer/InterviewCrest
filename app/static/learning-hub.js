(() => {
"use strict";
const search=document.querySelector("#hub-search"),group=document.querySelector("#hub-group"),clear=document.querySelector("#hub-clear");
const cards=[...document.querySelectorAll(".hub-card")];
function filter(){
 const q=search.value.trim().toLowerCase();let count=0;
 for(const card of cards){
  const match=(group.value==="all"||group.value===card.dataset.group)&&card.textContent.toLowerCase().includes(q);
  card.hidden=!match;if(match)count++;
 }
 document.querySelector("#hub-count").textContent=count+(count===1?" planned category":" planned categories");
 document.querySelector("#hub-empty").hidden=count!==0;
}
search.addEventListener("input",filter);group.addEventListener("change",filter);
clear.addEventListener("click",()=>{search.value="";group.value="all";filter();search.focus();});
filter();
})();
