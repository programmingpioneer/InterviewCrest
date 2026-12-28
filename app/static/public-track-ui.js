(() => {
 const start = (signal) => {

 const bar=document.querySelector("[data-program-filterbar]");
 if(!bar)return;
 const query=bar.querySelector("#program-topic-search");
 const choices=[...bar.querySelectorAll("[data-track-group]")];
 const chapters=[...document.querySelectorAll("[data-program-group]")];
 const status=bar.querySelector("[data-program-count]");
 const empty=document.querySelector("[data-program-empty]");
 let selected="";
 function apply(){
  const words=query.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  let count=0;
  for(const section of chapters){
   const active=!selected||section.dataset.programGroup===selected;
   const chapter=section.querySelector("h2").textContent.toLowerCase();
   let n=0;
   for(const card of section.querySelectorAll("[data-program-topic]")){
    const text=(chapter+" "+card.textContent).toLowerCase();
    card.hidden=!(active&&words.every(word=>text.includes(word)));
    if(!card.hidden)n++;
   }
   section.hidden=n===0;
   count+=n;
  }
  for(const button of choices)button.setAttribute("aria-pressed",String(button.dataset.trackGroup===selected));
  status.textContent=count?(count+" matching "+(count===1?"topic":"topics")):"No matching topics";
  empty.hidden=count>0;
 }
 query.addEventListener("input",apply);
 for(const b of choices)b.addEventListener("click",()=>{selected=b.dataset.trackGroup;apply();});
 bar.hidden=false;
 apply();

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/public-track-ui.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
