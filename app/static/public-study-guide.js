(() => {
 const start = (signal) => {

 "use strict";
 const guide=document.querySelector(".public-study");
 if(!guide)return;
 const switcher=guide.querySelector(".public-study-switch");
 const main=guide.querySelector("#public-lesson");
 const aside=guide.querySelector("#public-guide-topics");
 const buttons=[...switcher.querySelectorAll("[data-public-guide-view]")];
 const compact=matchMedia("(max-width: 800px)");
 let pane="lesson";
 function sync(){
  switcher.hidden=!compact.matches;
  main.hidden=compact.matches&&pane==="topics";
  aside.hidden=compact.matches&&pane==="lesson";
  for(const b of buttons)b.setAttribute("aria-pressed",String(b.dataset.publicGuideView===pane));
 }
 buttons.forEach(b=>b.addEventListener("click",()=>{pane=b.dataset.publicGuideView;sync();}));
 compact.addEventListener("change",sync,{signal});
 sync();
 const form=aside.querySelector(".public-guide-search");
 const query=form.querySelector("input");
 const chapters=[...aside.querySelectorAll(".public-course-chapter")];
 const defaultOpen=new Map(chapters.map(chapter=>[chapter,chapter.open]));
 const empty=aside.querySelector(".public-guide-empty");
 form.hidden=false;
 query.addEventListener("input",()=>{
  const text=query.value.trim().toLowerCase();
  let total=0;
  for(const chapter of chapters){
   let count=0;
   const title=chapter.querySelector("summary").textContent.toLowerCase();
   for(const link of chapter.querySelectorAll("a")){
    link.hidden=!(title+" "+link.textContent.toLowerCase()).includes(text);
    if(!link.hidden)count++;
   }
   chapter.hidden=count===0;
   chapter.open=text ? count>0 : defaultOpen.get(chapter);
   total+=count;
  }
  empty.hidden=total>0;
 });
 async function copy(text,status,label){
  try{await navigator.clipboard.writeText(text);status.textContent=label;}
  catch{status.textContent="Clipboard unavailable. Select and copy the text manually.";}
  status.hidden=false;
 }
 const share=guide.querySelector("[data-public-guide-share]");
 share.hidden=false;
 share.addEventListener("click",()=>copy(location.href,guide.querySelector("[data-public-guide-status]"),"Guide link copied."));
 const code=guide.querySelector("#encapsulation-code");
 if(code){
  const button=guide.querySelector("[data-copy-example]");
  const status=guide.querySelector("[data-copy-status]");
  button.hidden=false;button.addEventListener("click",()=>copy(code.textContent,status,"Code copied."));
 }

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/public-study-guide.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
