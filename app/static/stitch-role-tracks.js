(()=>{"use strict";
const root=document.getElementById("role-tracks-page");if(!root)return;
const $=id=>document.getElementById(id),cards=[...root.querySelectorAll("[data-role-slug]")],filters=[...root.querySelectorAll(".role-filter-btn")],levels=[...root.querySelectorAll(".level-btn")],search=$("role-track-search"),status=$("role-track-status"),empty=$("role-track-empty");
const titles={entry:"Entry",mid:"Mid-Level",senior:"Senior"};
const params=new URLSearchParams(location.search);
let domain=filters.some(x=>x.dataset.filter===params.get("domain"))?params.get("domain"):"all";
let level=Object.hasOwn(titles,params.get("level"))?params.get("level"):"mid";
const words=value=>value.toLowerCase().trim().split(/\s+/).filter(Boolean);
function filter(){
 const terms=words(search.value);let n=0;
 for(const card of cards){const visible=(domain==="all"||card.dataset.category===domain)&&terms.every(t=>(card.dataset.roleSlug+" "+card.textContent).toLowerCase().includes(t));card.hidden=!visible;if(visible)n++}
 for(const btn of filters)btn.setAttribute("aria-pressed",String(btn.dataset.filter===domain));
 empty.hidden=n>0;status.textContent=n+" of "+cards.length+" role tracks";root.dataset.empty=String(n===0)
}
function selectLevel(value){
 if(!Object.hasOwn(titles,value))return;level=value;
 for(const btn of levels)btn.setAttribute("aria-pressed",String(btn.dataset.level===level));
 for(const card of cards){card.querySelector(".level-badge").textContent=titles[level];const href=new URL("/guest/setup",location.origin);href.searchParams.set("role",card.dataset.roleSlug);href.searchParams.set("level",level);card.querySelector("[data-role-start]").href=href.pathname+href.search}
 $("custom-level-select").value=level;
}
for(const btn of filters)btn.addEventListener("click",()=>{domain=btn.dataset.filter;filter()});
for(const btn of levels)btn.addEventListener("click",()=>selectLevel(btn.dataset.level));
search.addEventListener("input",filter);search.addEventListener("keydown",e=>{if(e.key==="Escape"){search.value="";filter()}});
$("role-filter-reset").addEventListener("click",()=>{domain="all";search.value="";filter();search.focus()});
$("custom-level-select").addEventListener("change",e=>{if(Object.hasOwn(titles,e.target.value))selectLevel(e.target.value)});
selectLevel(level);filter();
})();
