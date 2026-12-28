(() => {
 const start = (signal) => {

"use strict";
const menu=document.querySelector("#topic-menu");
if(!menu)return;
const wide=window.matchMedia("(min-width: 901px)");
function sync(){menu.open=wide.matches&&!!menu.closest(".taxonomy-view");}
sync();wide.addEventListener("change",sync,{signal});

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/learning-topics.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
