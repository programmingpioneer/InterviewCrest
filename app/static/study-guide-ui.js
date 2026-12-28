(() => {
 const start = (signal) => {

 const guide = document.querySelector(".topic-workspace.guide-view");
 if (!guide) return;
 const heading=guide.querySelector(".hub-hero h1");
 if(heading&&guide.querySelector(".ic15-lesson")){
  heading.textContent="Encapsulation & Access Control";
  const sample=guide.querySelector("#sample-questions");
  const check=guide.querySelector("#quick-check");
  if(sample&&check)sample.after(check);
 }

 const topics = guide.querySelector("#topic-menu");
 const tabs = guide.querySelector(".study-mobile-tabs");
 const compact = matchMedia("(max-width: 1023px)");
 const buttons = [...tabs.querySelectorAll("[data-study-view]")];
 let current = "lesson";
 function layout(){
  guide.dataset.studyPanel = compact.matches ? current : "both";
  tabs.hidden = !compact.matches;
  if (!compact.matches || current === "topics") topics.open = true;
  for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.studyView === current));
 }
 buttons.forEach((b) => b.addEventListener("click", () => {
  current = b.dataset.studyView;
  layout();
 }));
 compact.addEventListener("change", layout,{signal});
 layout();

 const search = guide.querySelector("#study-route-search");
 const empty = guide.querySelector(".study-course-empty");
 const tree = guide.querySelector(".topic-tree");
 const initial = new Map([...tree.querySelectorAll("details")].map(e => [e, e.open]));
 search.closest("label").hidden = false;
 search.addEventListener("input", () => {
  const q = search.value.trim().toLowerCase();
  function filter(parent, inherited){
   let count = 0;
   for (const row of Array.from(parent.children).filter(e => e.matches("li"))) {
    const details = row.querySelector(":scope > details");
    const label = (details?.querySelector(":scope > summary") || row.querySelector(":scope > a"))?.textContent.toLowerCase() ?? "";
    const own = inherited || !q || label.includes(q);
    const descendants = details ? filter(details.querySelector(":scope > ul"), own) : 0;
    row.hidden = !own && !descendants;
    if (details) details.open = q ? !row.hidden : initial.get(details);
    if (!row.hidden) count++;
   }
   return count;
  }
  empty.hidden = filter(tree, false) > 0;
 });

 async function copy(text, status, success){
  status.hidden=false;
  try{
   if (!navigator.clipboard?.writeText) throw Error("Clipboard unavailable");
   await navigator.clipboard.writeText(text);
   status.textContent=success;
  }catch{
   status.textContent="Clipboard unavailable. You can select and copy the text manually.";
  }
 }
 const extras=guide.querySelector(".study-header-extras");
 const share=extras.querySelector("[data-share-guide]");
 const shareStatus=extras.querySelector("[data-share-status]");
 extras.hidden=false;
 share.addEventListener("click", async () => {
  const url=new URL(location.href);
  url.hash="";
  if(typeof navigator.share==="function"){
   try{await navigator.share({title:document.title,url:url.href});return;}
   catch(error){if(error.name==="AbortError") return;}
  }
  await copy(url.href,shareStatus,"Guide link copied.");
 });
 for (const button of guide.querySelectorAll("[data-copy-example]")) {
  button.hidden=false;
  button.addEventListener("click", () => {
   const source=guide.querySelector("#encapsulation-code");
   const status=guide.querySelector("[data-copy-status]");
   if(source&&status)copy(source.textContent,status,"Code copied.");
  });
 }

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/study-guide-ui.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
