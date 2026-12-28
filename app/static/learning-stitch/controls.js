(() => {
 const start = (signal) => {

  for (const screen of document.querySelectorAll("[data-export-mode]")) {
    const search=screen.querySelector('input[type=search],input[id*="search"]');
    const chips=[...screen.querySelectorAll("[data-filter],[data-chapter].chapter-chip,[data-chapter].chapter-chip-mobile")];
    const cards=[...screen.querySelectorAll("article[data-status],article[data-chapter]")];
    const sections=[...screen.querySelectorAll("[data-chapter-section]")];
    const count=screen.querySelector('[id$="visible-count"],[id*="matching-count"]');
    const empty=screen.querySelector('[id$="empty-filter-state"]');
    let filter="all";
    function render(){
      const q=(search?.value||"").trim().toLowerCase();
      let total=0;
      for(const card of cards){
        const key=card.dataset.status||card.dataset.chapter;
        card.hidden=!((filter==="all"||key===filter)&&card.textContent.toLowerCase().includes(q));
        if(!card.hidden)total++;
      }
      for(const sec of sections)sec.hidden=!sec.querySelector("article:not([hidden])");
      if(count)count.textContent=total+" matching "+(total===1?"topic":"topics");
      if(empty)empty.hidden=total>0;
    }
    for(const chip of chips)chip.addEventListener("click",()=>{
      filter=chip.dataset.filter||chip.dataset.chapter;
      for(const item of chips)item.setAttribute("aria-pressed",String(item===chip));
      render();
    });
    search?.addEventListener("input",render);
    if(cards.length)render();
    for(const btn of screen.querySelectorAll('[id$="pub-tab-lesson"],[id$="pub-tab-topics"]')){
      btn.addEventListener("click",()=>{
        const lesson=btn.id.endsWith("-lesson");
        screen.querySelector('[id$="pub-panel-lesson"]').hidden=!lesson;
        screen.querySelector('[id$="pub-panel-topics"]').hidden=lesson;
        for(const t of screen.querySelectorAll('[id*="pub-tab-"]')){
          t.setAttribute("aria-pressed",String(t===btn));
        }
      });
    }
    for(const btn of screen.querySelectorAll('button')){
      const label=btn.textContent.trim().toLowerCase();
      if(label==="copy code")btn.addEventListener("click",async()=>{
        const code=screen.querySelector("pre");
        if(!code)return;
        try{await navigator.clipboard.writeText(code.innerText);btn.textContent="Copied";}catch{btn.textContent="Select the code to copy";}
      });
      if(label==="share")btn.addEventListener("click",async()=>{
        try{await navigator.clipboard.writeText(location.href);btn.textContent="Link copied";}catch{btn.textContent="Copy the address to share";}
      });
      if(btn.dataset.showExample)btn.addEventListener("click",()=>{
        const output=document.getElementById(btn.dataset.showExample);
        if(output){output.textContent="Balance: 250 (expected output)";output.hidden=false;}
      });
      if(btn.hasAttribute("data-export-menu"))btn.addEventListener("click",()=>{
        const old=screen.querySelector(".export-menu");
        if(old){old.hidden=!old.hidden;btn.setAttribute("aria-expanded",String(!old.hidden));return;}
        const menu=document.createElement("nav");menu.className="export-menu";menu.setAttribute("aria-label","Page links");
        for(const [label,href] of [["Learning Hub",document.body.dataset.learningExport==="14"?"/learning-hub":"/learning-introduction"],["Practice history","/guest/history"],["Sign in","/login"]]){
          const a=document.createElement("a");a.href=href;a.textContent=label;menu.append(a);
        }
        btn.closest("header").after(menu);btn.setAttribute("aria-expanded","true");
      });
    }
  }

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/learning-stitch/controls.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
