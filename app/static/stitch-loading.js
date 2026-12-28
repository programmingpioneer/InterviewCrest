(() => {
 "use strict";
 if(window.ICStitchLoading)return;window.ICStitchLoading=true;
 const html=document.documentElement,reduce=matchMedia("(prefers-reduced-motion: reduce)");
 let pendingTimer,expiryTimer,stage=null,hardTimer;
 const main=()=>document.getElementById("main")||document.querySelector("main");
 const tags="h1,h2,h3,h4,h5,h6,p,li,dt,dd,label,span,strong,small,a,button,input,select,textarea,img,svg,video,canvas,progress";
 function clearRoute(){clearTimeout(pendingTimer);clearTimeout(expiryTimer);document.querySelector(".ic-route-skeleton")?.remove();delete html.dataset.icRoutePending;}
 function finishStage(){
  clearTimeout(hardTimer);
  if(stage){clearTimeout(stage.timer);stage.overlay.remove();stage.root.removeAttribute("data-ic-content-skeleton");
   if(stage.oldBusy===null&&stage.root.getAttribute("aria-busy")==="true")stage.root.removeAttribute("aria-busy");stage=null;}
  html.removeAttribute("data-ic-page-boot");
 }
 // Start before the body is parsed so a direct URL/reload does not flash real content.
 // This is a short presentation transition, not an artificial network request.
 html.setAttribute("data-ic-page-boot","");
 hardTimer=setTimeout(finishStage,1600);
 const make=(tag,cls)=>{const el=document.createElement(tag);if(cls)el.className=cls;return el;};
 function darkColor(value){
  const m=value.match(/rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)/);
  return m&&(.2126*Number(m[1])+.7152*Number(m[2])+.0722*Number(m[3])<95);
 }
 function isDark(el,root){
  for(let n=el;n&&n!==root.parentElement;n=n.parentElement){
   const bg=getComputedStyle(n).backgroundColor;
   if(bg!=="rgba(0, 0, 0, 0)"&&bg!=="transparent")return !!darkColor(bg);
  }
  return false;
 }
 function mountContent(root,{initial=false}={}){
  if(!root||!root.isConnected){finishStage();return;}
  if(root.closest(".call-stage[data-call-state=active]")||document.querySelector(".call-stage[data-call-state=active]")){finishStage();return;}
  if(stage)finishStage();
  const rr=root.getBoundingClientRect(),header=document.querySelector("header"),headerRect=header?.getBoundingClientRect();
  const top=Math.max(0,rr.top,headerRect&&headerRect.top<=1&&headerRect.bottom>0?headerRect.bottom:0);
  const left=Math.max(0,rr.left),right=Math.min(innerWidth,rr.right),bottom=Math.min(innerHeight,rr.bottom);
  if(right-left<40||bottom-top<40){finishStage();return;}
  const overlay=make("div","ic-content-skeleton");overlay.setAttribute("aria-hidden","true");overlay.dataset.icGeometrySkeleton="";
  Object.assign(overlay.style,{left:left+"px",top:top+"px",width:(right-left)+"px",height:(bottom-top)+"px"});
  const oldBusy=root.getAttribute("aria-busy"),shapes=make("div","ic-content-skeleton-shapes"),cards=[],bars=[];
  const visible=r=>r.width>4&&r.height>4&&r.bottom>top&&r.top<bottom&&r.right>left&&r.left<right;
  const add=(r,kind,dark=false,asText=false)=>{
   if(!visible(r))return;
   let x=Math.max(left,r.left),y=Math.max(top,r.top),w=Math.min(right,r.right)-x,h=Math.min(bottom,r.bottom)-y;
   if(w<4||h<4)return;
   if(asText){const hh=Math.max(7,Math.min(h*.72,32));y+=(h-hh)/2;h=hh;}
   const el=make("span","ic-geometry-"+kind+(dark?" ic-geometry-dark":""));
   Object.assign(el.style,{left:(x-left)+"px",top:(y-top)+"px",width:w+"px",height:h+"px"});
   (kind==="surface"?cards:bars).push(el);
  };
  // Use actual rendered card geometry and individual text line boxes. Never copy
  // names, transcripts, passwords, numbers or other text into placeholder nodes.
  const surfaces=root.querySelectorAll('section,article,aside,form,.g-card,.ic-account-card,[class*="rounded-xl"],[class*="rounded-2xl"],[class*="rounded-md"]');
  for(const el of surfaces){
   if(cards.length>=65)break;
   const r=el.getBoundingClientRect();if(!visible(r)||r.width<120||r.height<52)continue;
   const style=getComputedStyle(el),bg=style.backgroundColor;
   if(bg==="rgba(0, 0, 0, 0)"&&parseFloat(style.borderTopWidth)===0)continue;
   add(r,"surface",isDark(el,root));
  }
  const drawn=new Set();
  for(const el of root.querySelectorAll(tags)){
   if(bars.length>=190)break;
   const r=el.getBoundingClientRect();if(!visible(r))continue;
   if(el.closest("[hidden]")||el.closest(".ic-content-skeleton"))continue;
   const enclosing=el.parentElement?.closest("button,a,input,select,textarea,svg,video,canvas,progress");if(enclosing&&drawn.has(enclosing))continue;
   const tag=el.tagName.toLowerCase();
   // Material Symbols contain hidden ligature text, not ordinary text lines.
   // Draw the visible icon box only; it must never generate oversized bars.
   if(el.matches(".material-symbols-outlined,.material-symbols-rounded,.material-icons,[data-ic-icon]")||el.getAttribute("aria-hidden")==="true"){
     if(r.width<=40&&r.height<=40)add(r,"circle",isDark(el.parentElement||el,root));
     continue;
   }
   const cardControl=(tag==="button"||tag==="a")&&r.width>=100&&r.height>=64;
   if(!cardControl&&/^(button|input|select|textarea|img|video|canvas|svg|progress)$/.test(tag)){
     // A graphic, field or action gets its exact outer silhouette, not its data.
     const shape=tag==="svg"&&Math.abs(r.width-r.height)<8&&r.width>45?"circle":"block";
     add(r,shape,isDark(el.parentElement||el,root));drawn.add(el);continue;
   }
   if(!cardControl&&tag==="a"&&r.height>=28&&r.width>=44&&(parseFloat(getComputedStyle(el).borderTopWidth)>0||getComputedStyle(el).backgroundColor!=="rgba(0, 0, 0, 0)")){
     add(r,"block",isDark(el.parentElement||el,root));drawn.add(el);continue;
   }
   if(el.parentElement?.closest("a")&&drawn.has(el.parentElement.closest("a")))continue;
   for(const node of el.childNodes){
    if(node.nodeType!==Node.TEXT_NODE||!node.nodeValue.trim())continue;
    const range=document.createRange();range.selectNodeContents(node);
    for(const line of range.getClientRects()){if(bars.length>=190)break;add(line,"block",isDark(el,root),true);}
   }
  }
  if(!bars.length){finishStage();return;}
  shapes.append(...cards,...bars);overlay.append(shapes);document.body.append(overlay);
  root.setAttribute("data-ic-content-skeleton","");if(oldBusy===null)root.setAttribute("aria-busy","true");
  const now=performance.now();stage={overlay,root,oldBusy,timer:null};
  html.removeAttribute("data-ic-page-boot");
  clearTimeout(hardTimer);
  // A perceptible but bounded skeleton on every page entrance, even on a fast
  // local server. Font readiness may reveal sooner only after the entrance beat.
  const minimum=reduce.matches?100:240,maximum=700;
  hardTimer=setTimeout(finishStage,maximum);
  Promise.resolve(document.fonts?.ready).catch(()=>{}).then(()=>{
   if(stage?.overlay!==overlay)return;
   stage.timer=setTimeout(finishStage,Math.max(0,minimum-(performance.now()-now)));
  });
 }
 // Real pending route transitions: prior content is replaced visually, while the
 // destination's own geometry-driven skeleton mounts once its document is ready.
 function kind(path){if(/^\/(login|register|verify-email|forgot-password|reset-password)/.test(path))return "auth";if(/^\/guest\/(room|studio)/.test(path))return "live";if(/^\/guest\/(report|score|history)/.test(path)||path==="/my-progress")return "report";if(path.startsWith("/guest/setup"))return "setup";if(path.startsWith("/articles/"))return "article";return "content";}
 function showRoute(path){
  if(document.querySelector(".ic-route-skeleton"))return;
  const wrap=make("div","ic-route-skeleton");wrap.dataset.kind=kind(path);
  wrap.style.setProperty("--ic-skeleton-top",(document.querySelector("header")?.getBoundingClientRect().height||72)+"px");
  const inner=make("div","ic-route-skeleton-inner"),status=make("p","ic-loading-sr");status.setAttribute("role","status");status.textContent="Loading page.";inner.append(status);
  const title=make("div","ic-skeleton-title");for(let i=0;i<3;i++)title.append(make("span","ic-skeleton-block"));inner.append(title);
  const row=make("div","ic-skeleton-row");row.setAttribute("aria-hidden","true");
  for(let k=0;k<2;k++){const card=make("div","ic-skeleton-card");for(let i=0;i<6;i++)card.append(make("span","ic-skeleton-block"));row.append(card)}inner.append(row);
  const extra=make("div","ic-skeleton-extra");for(let i=0;i<3;i++){const card=make("div","ic-skeleton-card");for(let j=0;j<3;j++)card.append(make("span","ic-skeleton-block"));extra.append(card)}inner.append(extra);
  wrap.append(inner);document.body.append(wrap);html.dataset.icRoutePending="true";expiryTimer=setTimeout(clearRoute,10000);
 }
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",()=>mountContent(main(),{initial:true}),{once:true});
 else requestAnimationFrame(()=>mountContent(main(),{initial:true}));
 document.addEventListener("click",event=>{
  if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const a=event.target.closest("a[href]");if(!a||a.target||a.download)return;
  const url=new URL(a.href,location.href);
  if(url.origin!==location.origin||url.pathname===location.pathname&&url.search===location.search)return;
  if(document.querySelector(".call-stage[data-call-state=active]"))return;
  clearRoute();pendingTimer=setTimeout(()=>{if(event.defaultPrevented&&!html.hasAttribute("data-ic-loading"))return;showRoute(url.pathname)},120);
 });
 window.addEventListener("ic:public-mounted",()=>{clearRoute();mountContent(main())});
 // Report categories are already rendered; show the selected content immediately, without a fake loading delay.
 addEventListener("pageshow",event=>{clearRoute();if(event.persisted)mountContent(main())});addEventListener("pagehide",()=>{clearRoute();finishStage()});
 addEventListener("resize",()=>{if(stage)finishStage()});
 document.addEventListener("keydown",event=>{if(event.key==="Escape"){clearRoute();finishStage()}});
 new MutationObserver(()=>{if(!html.hasAttribute("data-ic-loading"))clearRoute()}).observe(html,{attributes:true,attributeFilter:["data-ic-loading"]});
})();
