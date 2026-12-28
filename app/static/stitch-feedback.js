(()=> {
  const root=document.querySelector("#feedback-page");
  if(!root)return;
  const tabs=[...root.querySelectorAll("[data-fb-role]")];
  function select(tab,focus=false){
    tabs.forEach(t=>{
      const selected=t===tab;
      t.setAttribute("aria-selected",String(selected));
      t.tabIndex=selected?0:-1;
      const panel=document.getElementById(t.getAttribute("aria-controls"));
      if(panel)panel.hidden=!selected;
    });
    if(focus)tab.focus();
  }
  tabs.forEach((tab,i)=>{
    tab.addEventListener("click",()=>select(tab));
    tab.addEventListener("keydown",event=>{
      const index=({ArrowRight:(i+1)%tabs.length,ArrowLeft:(i+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1})[event.key];
      if(index!==undefined){event.preventDefault();select(tabs[index],true);}
    });
  });
})();
