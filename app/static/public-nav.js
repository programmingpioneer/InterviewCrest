(() => {
"use strict";
const nav=document.querySelector("#public-nav"),toggle=document.querySelector("#public-menu-toggle");
if(!nav||!toggle)return;
const mobile=matchMedia("(max-width:1120px)");
function update(open){nav.hidden=mobile.matches&&!open;toggle.setAttribute("aria-expanded",String(mobile.matches&&open));}
function sync(){toggle.hidden=!mobile.matches;update(false);}
toggle.addEventListener("click",()=>update(nav.hidden));
document.addEventListener("keydown",event=>{if(event.key==="Escape"&&mobile.matches&&!nav.hidden){update(false);toggle.focus();}});
mobile.addEventListener("change",sync);sync();
})();
