(() => {
"use strict";
const menu=document.querySelector("#topic-menu");
if(!menu)return;
const wide=window.matchMedia("(min-width: 901px)");
function sync(){menu.open=wide.matches;}
sync();wide.addEventListener("change",sync);
})();
