(() => {
 const sidebar=document.querySelector("[data-nav-sidebar]"), mobile=matchMedia("(max-width:700px)");
 function disclosure(button,nav,query){
  let open=false;
  function sync(){button.hidden=!query.matches;nav.hidden=query.matches&&!open;button.setAttribute("aria-expanded",String(!nav.hidden));}
  button.addEventListener("click",()=>{open=!open;sync();});
  nav.addEventListener("click",event=>{const link=event.target.closest("a");if(query.matches&&link){open=false;sync();if(link.hash&&link.pathname===location.pathname){const target=document.getElementById(link.hash.slice(1));if(target){target.setAttribute("tabindex","-1");target.focus({preventScroll:true});}}}});
  document.addEventListener("keydown",event=>{if(event.key==="Escape"&&query.matches&&open){open=false;sync();button.focus();}});
  query.addEventListener("change",()=>{open=false;sync();});sync();
 }
 if(sidebar){
  const desktop=sidebar.querySelector(".nav-desktop"),shell=sidebar.closest(".workspace-shell"),wide=matchMedia("(min-width:1001px)");
  let compact=false;try{compact=localStorage.getItem("ic-nav-compact")==="1";}catch{}
  function sync(){desktop.hidden=!wide.matches;shell.classList.toggle("nav-compact",wide.matches&&compact);desktop.setAttribute("aria-pressed",String(wide.matches&&compact));}
  desktop.addEventListener("click",()=>{compact=!compact;try{localStorage.setItem("ic-nav-compact",compact?"1":"0");}catch{}sync();});wide.addEventListener("change",sync);sync();
  disclosure(sidebar.querySelector(".nav-mobile"),sidebar.querySelector("#workspace-links"),mobile);
 }
 const header=document.querySelector("[data-header-navigation]");if(header)disclosure(document.querySelector(".header-toggle"),header,matchMedia("(max-width:850px)"));
})();
