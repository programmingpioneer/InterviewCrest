(() => {
 function initialize(){
 const root=document.querySelector(".ic-score");if(!root)return;
 const current=root.querySelector("#tab-rewrite");if(current?.dataset.ready==="true")return;
 if(current)current.dataset.ready="true";
 const rewrite=root.querySelector("#tab-rewrite"),original=root.querySelector("#tab-original"),r=root.querySelector("#panel-rewrite"),o=root.querySelector("#panel-original");
 function select(first){r.hidden=!first;o.hidden=first;rewrite.setAttribute("aria-pressed",String(first));original.setAttribute("aria-pressed",String(!first));}
 rewrite.addEventListener("click",()=>select(true));original.addEventListener("click",()=>select(false));select(true);
 const menu=root.querySelector("#mobile-menu"),toggle=root.querySelector("#mobile-menu-btn");
 if(!menu||!toggle)return;
 toggle.addEventListener("click",()=>{menu.hidden=!menu.hidden;toggle.setAttribute("aria-expanded",String(!menu.hidden));});
 document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){menu.hidden=true;toggle.setAttribute("aria-expanded","false");toggle.focus();}});
 }
 window.ICInitQuickScore=initialize;
 initialize();
})();
