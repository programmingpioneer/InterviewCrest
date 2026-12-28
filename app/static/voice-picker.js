/* Native select stays the sole source of voice IDs. Progressive accessible picker. */
(() => {
 "use strict";
 const select=document.querySelector("#voice-select"),root=document.querySelector("#voice-picker"),trigger=document.querySelector("#voice-picker-trigger"),list=document.querySelector("#voice-picker-list"),value=document.querySelector("#voice-picker-value");
 if(!select||!root||!trigger||!list||!value)return;
 const label=document.querySelector("#voice-picker-label");
 let items=[],active=-1,typeBuffer="",typeTimer=0;
 const opened=()=>trigger.getAttribute("aria-expanded")==="true";
 function close(restore=false){
  if(!opened())return;trigger.setAttribute("aria-expanded","false");list.hidden=true;list.removeAttribute("aria-activedescendant");
  if(restore)trigger.focus({preventScroll:true});
 }
 function position(){
  if(!opened())return;
  const rect=trigger.getBoundingClientRect(),header=document.querySelector("header"),top=Math.max(8,header?.getBoundingClientRect().bottom||8);
  const below=Math.max(0,innerHeight-rect.bottom-12),above=Math.max(0,rect.top-top-12);
  const aboveUsed=below<200&&above>below;
  root.dataset.above=String(aboveUsed);
  list.style.setProperty("--voice-list-height",Math.floor(Math.min(320,Math.max(92,aboveUsed?above:below)))+"px");
 }
 function highlight(index,scroll=false){
  if(!items.length)return;
  active=Math.max(0,Math.min(items.length-1,index));
  items.forEach((e,i)=>e.dataset.active=String(i===active));
  list.setAttribute("aria-activedescendant",items[active].id);
  if(scroll){const row=items[active],top=row.offsetTop,bottom=top+row.offsetHeight;if(top<list.scrollTop)list.scrollTop=top;else if(bottom>list.scrollTop+list.clientHeight)list.scrollTop=bottom-list.clientHeight;}
 }
 function sync(){
  const wasOpen=opened(),previous=items[active]?.dataset.voiceValue;
  const chosen=select.selectedOptions[0];value.textContent=chosen?.textContent||"Select a voice";
  trigger.disabled=select.disabled;list.replaceChildren();items=[];
  for(const group of select.querySelectorAll("optgroup")){
   const container=document.createElement("div");container.className="ic-voice-picker-group";container.setAttribute("role","group");container.setAttribute("aria-label",group.label);
   const heading=document.createElement("div");heading.className="ic-voice-picker-heading";heading.setAttribute("aria-hidden","true");heading.textContent=group.label;container.append(heading);
   for(const option of group.querySelectorAll('option')){
    if(option.disabled||!option.value)continue;
    const row=document.createElement("div");row.className="ic-voice-picker-option";row.id="ic-voice-option-"+items.length;row.dataset.voiceValue=option.value;row.setAttribute("role","option");row.setAttribute("aria-selected",String(option.value===select.value));
    const text=document.createElement("span");text.textContent=option.textContent;const check=document.createElement("span");check.className="ic-voice-picker-check";check.setAttribute("aria-hidden","true");row.append(text,check);container.append(row);items.push(row);
   }
   if(container.children.length>1)list.append(container);
  }
  if(!items.length){trigger.disabled=true;close();return;}
  if(wasOpen){highlight(items.findIndex(e=>e.dataset.voiceValue===(previous||select.value)));position();}
 }
 function open(){
  if(trigger.disabled)return;sync();if(!items.length)return;
  list.hidden=false;trigger.setAttribute("aria-expanded","true");position();
  highlight(items.findIndex(row=>row.dataset.voiceValue===select.value),true);list.focus({preventScroll:true});
 }
 function choose(row){
  const next=row?.dataset.voiceValue;if(!next||!Array.from(select.options).some(o=>o.value===next&&!o.disabled))return;
  if(select.value!==next){select.value=next;select.dispatchEvent(new Event("change",{bubbles:true}));}
  sync();close(true);
 }
 trigger.addEventListener("click",()=>opened()?close(true):open());
 trigger.addEventListener("keydown",e=>{if(["ArrowDown","ArrowUp"].includes(e.key)){e.preventDefault();open();}});
 list.addEventListener("click",e=>choose(e.target.closest("[data-voice-value]")));
 list.addEventListener("keydown",e=>{
  if(e.key==="Escape"){e.preventDefault();close(true);return;}
  if(e.key==="Tab"){close(true);return;}
  if(["ArrowDown","ArrowUp","Home","End"].includes(e.key)){e.preventDefault();highlight(e.key==="Home"?0:e.key==="End"?items.length-1:active+(e.key==="ArrowDown"?1:-1),true);return;}
  if(e.key==="Enter"||e.key===" "){e.preventDefault();choose(items[active]);return;}
  if(e.key.length===1&&!e.ctrlKey&&!e.altKey&&!e.metaKey){typeBuffer+=e.key.toLowerCase();clearTimeout(typeTimer);typeTimer=setTimeout(()=>{typeBuffer=""},650);const i=items.findIndex(row=>row.textContent.toLowerCase().startsWith(typeBuffer));if(i>=0)highlight(i,true);}
 });
 document.addEventListener("pointerdown",e=>{if(opened()&&!root.contains(e.target))close();},{passive:true});
 document.addEventListener("focusin",e=>{if(opened()&&!root.contains(e.target))close();});
 window.addEventListener("resize",position,{passive:true});
 window.addEventListener("scroll",position,{passive:true});
 select.addEventListener("change",sync);window.addEventListener("ic:voice-option",sync);
 if(typeof MutationObserver!=="undefined")new MutationObserver(sync).observe(select,{childList:true,subtree:true,attributes:true,attributeFilter:["disabled"]});
 sync();select.hidden=true;select.tabIndex=-1;if(label)label.htmlFor=trigger.id;root.hidden=false;
})();
