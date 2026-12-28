(() => {
  "use strict";
  function start(signal) {
    const root=document.getElementById("history-archive");if(!root)return;
    const rows=[...root.querySelectorAll("[data-history-row]")], pills=[...root.querySelectorAll("[data-filter]")],
          search=root.querySelector("#account-history-search"), message=root.querySelector("#account-history-results"),
          empty=root.querySelector("#account-history-empty"),clear=root.querySelector("#archive-clear");
    let mode="all";
    function filter(){
      const q=search.value.trim().toLocaleLowerCase();
      let count=0;
      for(const row of rows){
        const match=(mode==="all"||row.dataset.format===mode)&&(!q||(row.dataset.search+" "+row.textContent).toLocaleLowerCase().includes(q));
        row.hidden=!match;if(match)count++;
      }
      pills.forEach(p=>p.setAttribute("aria-pressed",String(p.dataset.filter===mode)));
      empty.hidden=count!==0;
      empty.querySelector("h3").textContent=rows.length?"No matching sessions found":"No saved practice yet";
      empty.querySelector("p").textContent=rows.length?"Try clearing your search query or switching back to All Sessions.":"Complete an interview and save your report to begin your archive.";
      clear.hidden=!rows.length||(!q&&mode==="all");
      message.textContent=count+" of "+rows.length+" saved interviews";
    }
    for(const pill of pills)pill.addEventListener("click",()=>{mode=pill.dataset.filter;filter()},{signal});
    search.addEventListener("input",filter,{signal});
    clear.addEventListener("click",()=>{mode="all";search.value="";filter();search.focus()},{signal});
    filter();
  }
  const registry=window.ICPageInitializers ||= new Map();
  registry.set("/v2-static/stitch-history.js",start);
  if(!document.currentScript?.dataset.icModule&&!document.documentElement.hasAttribute("data-ic-loading")){
    const scope=window.ICPageScope ||= new AbortController();start(scope.signal);
  }
})();
