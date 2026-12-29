/* One-time, non-blocking public scroll motion and accessible selected-state markers. */
(() => {
 "use strict";
 if(window.ICMotionPolish)return;window.ICMotionPolish=true;
 const reduce=matchMedia("(prefers-reduced-motion: reduce)");
 const groups=new Map(), active=new Map();
 let revealObserver=null,gridObserver=null,resizeObserver=null,frame=0,gridVisible=false;
 const groupSelector='nav[aria-label="Primary navigation"],.ic-archive-shell-nav,[role="tablist"],#speed-options';
 const activeSelector='[aria-current="page"],[aria-selected="true"],[aria-pressed="true"]';
 const visible=el=>Boolean(el&&el.isConnected&&el.getClientRects().length&&!el.closest("[hidden]"));
 function finish(el){const a=active.get(el);if(a){a.cancel();active.delete(el)}}
 function animate(el,frames,options){if(reduce.matches||document.hidden||typeof el.animate!=="function")return;
  finish(el);const a=el.animate(frames,options);active.set(el,a);a.onfinish=a.oncancel=()=>{if(active.get(el)===a)active.delete(el)};
 }
 function gridState(){const grid=document.querySelector(".ic-motion-grid");if(grid)grid.dataset.motionGridActive=String(gridVisible&&!reduce.matches&&!document.hidden)}
 function updateGroups(){
  frame=0;
  const fresh=new Set(document.querySelectorAll(groupSelector));
  for(const [g,entry] of groups)if(!fresh.has(g)||!g.isConnected){finish(entry.marker);entry.marker.remove();resizeObserver?.unobserve(g);groups.delete(g)}
  for(const g of fresh){
   // Group may be nested under another tablist or in an inactive report panel.
   const target=[...g.querySelectorAll(activeSelector)].find(el=>el.closest(groupSelector)===g&&visible(el));
   let entry=groups.get(g);
   if(!entry){const marker=document.createElement("span");marker.className="ic-selection-marker";marker.hidden=true;marker.setAttribute("aria-hidden","true");g.classList.add("ic-selection-group");g.append(marker);entry={marker,last:null,target:null};groups.set(g,entry);resizeObserver?.observe(g)}
   if(!visible(g)||!target||g.scrollWidth>g.clientWidth+3){entry.marker.hidden=true;entry.last=null;entry.target=null;finish(entry.marker);continue}
   const bounds=g.getBoundingClientRect(),r=target.getBoundingClientRect(),inset=Math.min(9,r.width*.12);
   if(r.width<20||r.height<12){entry.marker.hidden=true;entry.last=null;continue}
   const rect={x:r.left-bounds.left-g.clientLeft+g.scrollLeft+inset,y:r.bottom-bounds.top-g.clientTop+g.scrollTop-5,w:Math.max(8,r.width-inset*2)};
   const marker=entry.marker,old=entry.last,changed=entry.target!==target;
   const transform=t=>"translate("+t.x+"px,"+t.y+"px)";
   // Clear any old transform animation before committing new final geometry.
   if(changed)finish(marker);
   marker.hidden=false;marker.style.width=rect.w+"px";marker.style.transform=transform(rect);
   if(changed&&old){
    const sameRow=Math.abs(old.y-rect.y)<12;
    if(sameRow)animate(marker,[{transform:transform(old),width:old.w+"px"},{transform:transform(rect),width:rect.w+"px"}],{duration:340,easing:"cubic-bezier(.2,.72,.26,1)"});
    else animate(marker,[{opacity:.25},{opacity:.95}],{duration:280,easing:"ease-out"});
   }
   entry.last=rect;entry.target=target;
  }
 }
 function schedule(){if(!frame)frame=requestAnimationFrame(updateGroups)}
 function observeReveals(){
  revealObserver?.disconnect();gridObserver?.disconnect();gridVisible=false;gridState();
  if(typeof IntersectionObserver==="undefined"||reduce.matches)return;
  const grid=document.querySelector(".ic-motion-grid");
  if(grid){gridObserver=new IntersectionObserver(es=>{gridVisible=es[0]?.isIntersecting===true;gridState()},{threshold:0});gridObserver.observe(grid)}
  // Keep auth, settings, live calls, timers and report controls instant.
  if(!document.body.matches("[data-public-page]")||document.body.dataset.publicPage==="public-profile")return;
  const main=document.querySelector("main");if(!main)return;
  const sections=[...main.querySelectorAll("section")].filter(el=>!el.parentElement.closest("section")&&visible(el)&&el.id!=="studio"&&el.getBoundingClientRect().top>=innerHeight*.72);
  revealObserver=new IntersectionObserver(entries=>{
   for(const entry of entries){
    if(!entry.isIntersecting)continue;
    const el=entry.target;revealObserver.unobserve(el);
    if(el.dataset.icMotionRevealed==="true"||!visible(el))continue;
    el.dataset.icMotionRevealed="true";
    if(el.contains(document.activeElement)||reduce.matches||document.hidden)continue;
    const r=el.getBoundingClientRect(),index=sections.indexOf(el),side=innerWidth>=900&&r.left>16&&r.right<innerWidth-16?(index%2===0?-10:10):0;
    // Never hide the content, lock scroll, or translate a full width section sideways.
    animate(el,[{opacity:.88,transform:"translate("+side+"px,10px)"},{opacity:1,transform:"translate(0,0)"}],{duration:innerWidth<=800?340:520,easing:"cubic-bezier(.2,.72,.26,1)"});
   }
  },{threshold:0,rootMargin:"0px 0px -7% 0px"});
  for(const el of sections)if(el.dataset.icMotionRevealed!=="true")revealObserver.observe(el);
 }
 // Shared pointer feedback. One small compositor-transformed glow, never
 // repaint the whole page gradient or replace the system cursor.
 const finePointer=matchMedia("(hover: hover) and (pointer: fine)");
 let ambient=null,glow=null,pointerFrame=0,pointer=null;
 function clearPointer(){
  if(pointerFrame)cancelAnimationFrame(pointerFrame);pointerFrame=0;pointer=null;
  if(glow&&glow.dataset.visible!=="false")glow.dataset.visible="false";
 }
 function setupAmbient(){
  clearPointer();ambient=document.querySelector("main");
  ambient?.classList.add("ic-ambient-surface");
  if(!glow){glow=document.createElement("span");glow.className="ic-pointer-glow";glow.dataset.visible="false";glow.setAttribute("aria-hidden","true");document.body.append(glow);}
 }
 function excluded(target){return !!target?.closest?.("video,canvas,#room-cam-frame,#ai-call-tile,[data-interviewer-avatar],input:not([type=radio]):not([type=checkbox]):not([type=button]):not([type=submit]),textarea,select,[contenteditable=true],[role=dialog],dialog");}
 function movePointer(e){
  if(!ambient||reduce.matches||!finePointer.matches||document.hidden||e.pointerType==="touch"||!ambient.contains(e.target)||excluded(e.target)){
   clearPointer();return;
  }
  pointer={x:e.clientX,y:e.clientY};
  if(!pointerFrame)pointerFrame=requestAnimationFrame(()=>{
   pointerFrame=0;if(!pointer||!glow)return;
   glow.style.transform="translate3d("+Math.round(pointer.x)+"px,"+Math.round(pointer.y)+"px,0) translate(-50%,-50%)";
   if(glow.dataset.visible!=="true")glow.dataset.visible="true";
  });
 }
 let pulse=null,pulseTimer=0,tap=null;
 function clearPulse(){clearTimeout(pulseTimer);pulse?.remove();pulse=null;}
 function showPulse(e,touch){
  if(reduce.matches||document.hidden||excluded(e.target)||e.target.closest?.("[disabled],[aria-disabled=true]"))return;
  clearPulse();
  const el=document.createElement("span");el.className="ic-pointer-pulse";el.setAttribute("aria-hidden","true");
  el.dataset.touch=String(touch);
  el.style.setProperty("--ic-pulse-x",e.clientX+"px");el.style.setProperty("--ic-pulse-y",e.clientY+"px");
  document.body.append(el);pulse=el;
  el.addEventListener("animationend",()=>{if(pulse===el)clearPulse()},{once:true});
  pulseTimer=setTimeout(clearPulse,700);
 }
 // Pointer-up on a genuine short touch (not a scroll/drag) also works on
 // browsers that synthesize a MouseEvent without touch sourceCapabilities.
 function startPulse(e){
  if(e.button!==0||e.isPrimary===false||reduce.matches)return;
  if(e.pointerType==="touch"){
   if(!excluded(e.target))tap={id:e.pointerId,x:e.clientX,y:e.clientY,when:performance.now()};
   return;
  }
  if(finePointer.matches)showPulse(e,false);
 }
 function moveTap(e){if(tap?.id===e.pointerId&&Math.hypot(e.clientX-tap.x,e.clientY-tap.y)>10)tap=null;}
 function finishTap(e){if(tap?.id!==e.pointerId)return;
  const valid=Math.hypot(e.clientX-tap.x,e.clientY-tap.y)<=10&&performance.now()-tap.when<500;tap=null;
  if(valid)showPulse(e,true);
 }
 document.addEventListener("pointerdown",startPulse,{passive:true});
 document.addEventListener("pointermove",moveTap,{passive:true});
 document.addEventListener("pointerup",finishTap,{passive:true});
 document.addEventListener("pointercancel",()=>{tap=null},{passive:true});
 window.addEventListener("pagehide",clearPulse);
 reduce.addEventListener?.("change",clearPulse);
 document.addEventListener("pointermove",movePointer,{passive:true});
 document.addEventListener("pointerleave",clearPointer,{passive:true});
 document.addEventListener("scroll",()=>{clearPointer();tap=null},{passive:true,capture:true});
 document.addEventListener("visibilitychange",()=>{if(document.hidden){tap=null;clearPointer();clearPulse();}});
 finePointer.addEventListener?.("change",clearPointer);
 function boot(){setupAmbient();observeReveals();schedule()}
 if(typeof ResizeObserver!=="undefined")resizeObserver=new ResizeObserver(schedule);
 new MutationObserver(records=>{if(records.some(r=>!r.target.classList?.contains("ic-selection-marker")&&r.target.closest?.(groupSelector)))schedule()}).observe(document.body,{subtree:true,attributes:true,attributeFilter:["aria-current","aria-selected","aria-pressed","hidden"]});
 document.addEventListener("focusin",e=>{for(const el of active.keys())if(el.contains(e.target))finish(el)});
 document.addEventListener("visibilitychange",gridState);
 window.addEventListener("resize",schedule,{passive:true});
 window.addEventListener("ic:public-mounted",boot);
 window.addEventListener("pageshow",e=>{if(e.persisted)boot()});
 window.addEventListener("pagehide",()=>{for(const el of active.keys())finish(el);gridVisible=false;gridState();clearPointer()});
 reduce.addEventListener?.("change",()=>{for(const el of active.keys())finish(el);boot()});
 document.fonts?.ready.then(schedule).catch(()=>{});
 boot();
})();
