(() => {
 const start = (signal) => {

 "use strict";
 const page=document.querySelector(".public-learning-flow");
 if(page){
  const search=page.querySelector("#public-hub-search");
  const filters=[...page.querySelectorAll("[data-track-filter]")];
  const cards=[...page.querySelectorAll("[data-public-track]")];
  const index=[...page.querySelector("#public-topic-search-index").content.querySelectorAll("[data-track][data-href]")];
  const results=cards.map(card=>{
   const items=index.filter(item=>item.dataset.track===card.dataset.publicTrack);
   const normal=card.querySelector(".public-track-links");
   const hits=document.createElement("ul");
   hits.className="public-track-links";
   hits.setAttribute("aria-label","Matching topic previews");
   hits.hidden=true;
   normal?.after(hits);
   return {card,normal,hits,items,searchable:(card.textContent+" "+card.dataset.search).toLowerCase()};
  });
  const count=page.querySelector("[data-public-search-count]");
  const empty=page.querySelector("[data-public-empty]");
  const matches=(value,words)=>words.every(word=>value.includes(word));
  let selected="all";
  function apply(){
   const words=search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
   let n=0,planned=0;
   for(const {card,normal,hits,items,searchable} of results){
    const found=words.length?items.filter(item=>matches(item.dataset.search.toLowerCase(),words)):[];
    const show=(selected==="all"||card.dataset.publicTrack===selected)&&(matches(searchable,words)||found.length>0);
    card.hidden=!show;
    if(show){if(card.dataset.publicTrack==="planned")planned++;else n++;}
    if(!normal)continue;
    normal.hidden=found.length>0;
    hits.hidden=!found.length;
    hits.replaceChildren(...found.map(item=>{
     const li=document.createElement("li"),link=document.createElement("a");
     link.href=item.dataset.href;
     link.textContent=item.textContent.trim();
     li.append(link);
     return li;
    }));
   }
   for(const button of filters)button.setAttribute("aria-pressed",String(button.dataset.trackFilter===selected));
   count.textContent=n===0&&!planned?"No matching tracks.":(n?n+" matching "+(n===1?"track":"tracks"):"")+(planned?(n?" · ":"")+"1 planned group":"");
   empty.hidden=n+planned>0;
  }
  function clear(){
   selected="all";search.value="";apply();search.focus();
  }
  page.querySelector("[data-public-search]").hidden=false;
  search.addEventListener("input",apply);
  search.addEventListener("keydown",e=>{
   if(e.key!=="Enter")return;
   e.preventDefault();
   page.querySelector(".public-track-card:not([hidden]) .public-track-links:not([hidden]) a")?.focus();
  });
  page.querySelector("[data-clear-public]").addEventListener("click",clear);
  for(const button of filters)button.addEventListener("click",()=>{
   selected=button.dataset.trackFilter;
   apply();
  });
  document.addEventListener("keydown",e=>{
   if(!(e.ctrlKey||e.metaKey)||e.key.toLowerCase()!=="k"||e.altKey||e.shiftKey)return;
   e.preventDefault();search.focus();
  },{signal});
  // Keep old public preview links usable now that the duplicate reader is gone.
  function followLegacyPreview(){
   const id=location.hash.slice(1);
   const topic=index.find(item=>item.dataset.previewId===id);
   if(topic){location.replace(topic.dataset.href);return;}
   const key=id.startsWith("track-")?id.slice(6):"";
   const known=cards.some(card=>card.dataset.publicTrack===key)||["cybersecurity","university-admission"].includes(key);
   if(key&&known&&key!=="planned")location.replace(page.classList.contains("candidate-public-hub")?"/learning-hub/"+key:"/v2-static/public-tracks/"+key+".html");
  }
  addEventListener("hashchange",followLegacyPreview,{signal});
  followLegacyPreview();
  apply();
 }
 if("IntersectionObserver" in window&&matchMedia("(prefers-reduced-motion: no-preference)").matches){
  const observe=new IntersectionObserver(entries=>{
   for(const entry of entries)if(entry.isIntersecting){
    entry.target.classList.add("public-flow-arrived");observe.unobserve(entry.target);
   }
  },{threshold:.12});
  document.querySelectorAll("[data-flow-reveal]").forEach(el=>observe.observe(el));
  signal.addEventListener("abort",()=>observe.disconnect(),{once:true});
 }

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/public-learning-flow.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
