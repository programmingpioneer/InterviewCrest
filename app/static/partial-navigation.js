(() => {
 "use strict";
 if(window.ICPartialNav)return;
 window.ICPartialNav=true;
 const candidate=new Set(['/interview/history','/profile','/settings']);
 const publicRoutes=new Set(['/','/features','/how-it-works','/learning-introduction','/help','/privacy','/terms','/cookies','/contact','/about','/interview/permissions','/interview/devices','/learning']);
 const workspace=/^\/(?:learning-hub(?:\/[a-z0-9-]+){0,2}|saved-topics|saved-questions|my-progress|interview\/results\/\d+)$/;
 const candidateAsset='/v2-static/learning-stitch/software-engineering-category.html';
 const publicAssets=/^\/v2-static\/public-(?:tracks|guides)\/(?:[a-z0-9-]+\/)*[a-z0-9-]+\.html$/;
 const allowedModules=new Set(['public-nav','shared-nav','help-search','public-learning-flow','public-track-ui','public-study-guide','public-guide-access','ic15-public-guide','learning-stitch/controls','learning','navigation','learning-hub','learning-topics','study-guide-ui','curriculum-ui','personal','learning-reader','guide-bookmarks','practice-progress','automatic-rubrics','interview-flows','saved-topics-shell','legacy-public-guide'].map(s=>'/v2-static/'+s+'.js'));
 const registry=window.ICPageInitializers ||= new Map();
 let scope=window.ICPageScope ||= new AbortController();
 let current=new URL(location.href), controller=null;
 const publicGuides=new Set(["behavioral/collaboration", "behavioral/conflict-resolution", "behavioral/ownership", "behavioral/star-examples", "data-science-ai/data-manipulation", "data-science-ai/joins", "data-science-ai/queries", "hr-general/strengths-and-weaknesses", "software-engineering/abstraction", "software-engineering/classes-and-objects", "software-engineering/encapsulation", "software-engineering/inheritance", "software-engineering/polymorphism", "software-engineering/python", "software-engineering/relational-databases", "software-engineering/sql", "software-engineering/stacks-and-queues", "software-engineering/testing", "software-engineering/transactions", "software-engineering/version-control", "web-development/accessibility", "web-development/html-and-css", "web-development/http-and-apis", "web-development/javascript"]);
 const publicTracks=new Set(["behavioral", "cybersecurity", "data-science-ai", "hr-general", "software-engineering", "university-admission", "web-development"]);
 function canonicalLearning(url){
  if(url.origin!==location.origin)return url;
  const path=url.pathname;
  if(path==='/learning-hub')return new URL('/learning-introduction',url.origin);
  if(path==='/v2-static/learning-stitch/software-engineering-category.html')return new URL('/v2-static/public-tracks/software-engineering.html',url.origin);
  if(path.startsWith('/learning-hub/')){
   const key=path.slice('/learning-hub/'.length);
   if(publicGuides.has(key))return new URL('/v2-static/public-guides/'+key+'.html'+url.hash,url.origin);
   const track=key.split('/')[0];return new URL(publicTracks.has(track)?'/v2-static/public-tracks/'+track+'.html':'/learning-introduction',url.origin);
  }
  return url;
 }
 function normalizeLearningLinks(root=document){for(const a of root.querySelectorAll('a[href]')){try{const old=new URL(a.href,location.origin),next=canonicalLearning(old);if(old.href!==next.href)a.setAttribute('href',next.pathname+next.search+next.hash);}catch{}}}
 const group=u=>u.origin!==location.origin?'':(candidate.has(u.pathname)||workspace.test(u.pathname)||u.pathname===candidateAsset)?'candidate':publicRoutes.has(u.pathname)||publicAssets.test(u.pathname)?'public':'';
 let currentGroup=group(current);
 if(!currentGroup)return;
 normalizeLearningLinks();
 const style=document.createElement('link');style.rel='stylesheet';style.href='/v2-static/partial-navigation.css';document.head.append(style);
 function state(scroll=window.scrollY){return {...history.state,icPartial:true,icScroll:scroll};}
 history.replaceState(state(),'',current.href);
 history.scrollRestoration='manual';
 const updateScroll=()=>{if(location.href===current.href&&!controller)history.replaceState(state(),'',current.href);};
 let scrollTimer;
 addEventListener('scroll',()=>{ clearTimeout(scrollTimer);scrollTimer=setTimeout(updateScroll,100);},{passive:true});
 function readyStyle(href,signal){
  const link=document.createElement('link');link.rel='stylesheet';link.href=href;link.media='print';
  return new Promise((resolve,reject)=>{
   link.onload=()=>resolve(link);link.onerror=()=>{link.remove();reject(Error('Stylesheet unavailable'));};
   const cancel=()=>{link.remove();reject(new DOMException('Cancelled','AbortError'));};link.icCancel=cancel;signal.addEventListener('abort',cancel,{once:true});
   document.head.append(link);
  });
 }
 async function prepPublic(doc,signal,parity=false){
  if(!parity&&!doc.body.classList.contains('public-v3')&&!doc.body.hasAttribute('data-learning-export')&&!doc.body.classList.contains('candidate-v2')&&!doc.body.classList.contains('workspace'))throw Error('Unrecognized public shell');
  const scripts=[...doc.querySelectorAll('script')];
  const keys=parity?[]:scripts.map(s=>s.getAttribute('src')).filter(s=>s&&!s.includes('/partial-navigation.js')).map(s=>{const u=new URL(s,location.origin);return u.origin===location.origin?u.pathname:s;});
  if(!parity&&(scripts.some(s=>!s.src&&s.textContent.trim())||keys.some(s=>!allowedModules.has(s))))throw Error('Unsupported page script');
  const incoming=(parity?['/v2-static/stitch-fonts.css','/v2-static/candidate-stitch/exports.css','/v2-static/candidate-stitch/parity.css','/v2-static/shared-nav.css']:[...doc.querySelectorAll('link[rel=stylesheet]')].map(l=>l.getAttribute('href'))).map(h=>new URL(h,location.origin).href);
  if(incoming.some(h=>new URL(h).origin!==location.origin))throw Error('External stylesheet');
  const old=[...document.querySelectorAll('head link[rel=stylesheet]')].filter(l=>l!==style);
  const loaded=await Promise.all(incoming.filter(h=>!old.some(l=>l.href===h&&!l.disabled)).map(h=>readyStyle(h,signal)));
  return {keys,incoming,old,loaded,signal};
 }
 function syncAttributes(a,b){
  for(const attr of [...a.attributes])if(!b.hasAttribute(attr.name))a.removeAttribute(attr.name);
  for(const attr of [...b.attributes])a.setAttribute(attr.name,attr.value);
 }
 function keep(old,next){
  if(!old||!next)return;
  syncAttributes(old,next);old.replaceChildren(...next.childNodes);next.replaceWith(old);
 }
 function installCandidate(mount,plan){
  scope.abort();scope=window.ICPageScope=new AbortController();
  applyStyles(plan);
  const old=document.querySelector('.candidate-source');
  if(!old){
   const skip=document.createElement('a');skip.href='#';skip.className='ref-candidate-skip';skip.textContent='Skip to content';skip.addEventListener('click',e=>{e.preventDefault();[...document.querySelectorAll('[data-ref-main]')].find(el=>el.getClientRects().length)?.focus();});
   document.body.className='candidate-source-active';const shared=document.querySelector('body > .ic-shared-nav');document.body.replaceChildren(skip,...(shared?[shared]:[]),mount);return;
  }
  for(const mode of ['desktop','mobile']){
   const before=old.querySelector('[data-ref-mode='+mode+']'),after=mount.querySelector('[data-ref-mode='+mode+']');
   if(!before||!after)throw Error('Missing candidate layout');
   for(const sel of ['aside','header','nav[aria-label="Mobile workspace navigation"]'])keep(before.querySelector(sel),after.querySelector(sel));
  }
  old.replaceChildren(...mount.childNodes);
 }
 function applyStyles(plan){
  for(const l of plan.old)if(!plan.incoming.includes(l.href)||l.disabled)l.remove();
  for(const l of plan.loaded){plan.signal.removeEventListener('abort',l.icCancel);l.media='all';}
 }
 async function startPublic(doc,plan,signal){
  scope.abort();scope=window.ICPageScope=new AbortController();applyStyles(plan);
  const same=document.body.classList.contains('public-v3')&&doc.body.classList.contains('public-v3')&&document.querySelector('body > header')&&doc.querySelector('body > header')&&document.getElementById('main')&&doc.getElementById('main');
  if(same){
   const main=doc.getElementById('main');main.querySelectorAll('script').forEach(s=>s.remove());
   document.getElementById('main').replaceWith(main);
  }else{
   doc.body.querySelectorAll('script').forEach(s=>s.remove());
   const before=document.querySelector('[data-nav-sidebar]'),after=doc.querySelector('[data-nav-sidebar]');
   if(before&&after)keep(before,after);
   syncAttributes(document.body,doc.body);
   document.body.replaceChildren(...doc.body.childNodes);
  }
  // CSS and same-origin scripts are from the app's allowlisted modules only.
  document.documentElement.setAttribute('data-ic-loading','');
  try{
   for(const key of plan.keys){
    if(signal.aborted)return;
    if(!registry.has(key)){
     await new Promise((resolve,reject)=>{
      const s=document.createElement('script');s.src=key;s.onload=resolve;s.onerror=reject;document.head.append(s);
     });
    }
    registry.get(key)?.(scope.signal);
   }
  }finally{document.documentElement.removeAttribute('data-ic-loading');}
 }
 function resetFocus(url,scroll){
  const visible=[...document.querySelectorAll('main,[data-ref-main]')].find(el=>el.getClientRects().length);
  const hash=url.hash.slice(1);
  let anchor=null;try{anchor=hash&&document.getElementById(decodeURIComponent(hash));}catch{}
  if(anchor){anchor.scrollIntoView();anchor.setAttribute('tabindex','-1');anchor.focus({preventScroll:true});}
  else{
   if(visible){visible.setAttribute('tabindex','-1');visible.focus({preventScroll:true});}
   window.scrollTo(0,scroll||0);
  }
 }
 async function navigate(url,pop=false,scroll=0){
  controller?.abort();
  const task=new AbortController();controller=task;
  const signal=task.signal;
  document.documentElement.classList.add('ic-loading');
  try{
   const response=await fetch(url.href,{credentials:'same-origin',cache:'no-store',signal,headers:{Accept:'text/html'}});
   if(!response.ok||response.redirected||!response.headers.get('content-type')?.includes('text/html'))throw Error('Standard navigation required');
   const doc=new DOMParser().parseFromString(await response.text(),'text/html');
   let plan,mount;
   if(candidate.has(url.pathname)){
    if(!window.ICCandidatePrepare){
     document.documentElement.setAttribute('data-ic-loading','');
     try{await new Promise((resolve,reject)=>{const script=document.createElement('script');script.src='/v2-static/candidate-stitch/parity.js';script.onload=resolve;script.onerror=reject;document.head.append(script);});}finally{document.documentElement.removeAttribute('data-ic-loading');}
    }
    if(!window.ICCandidatePrepare)throw Error('Candidate renderer unavailable');
    mount=await window.ICCandidatePrepare(doc,url.pathname,signal,url.href);
    if(!mount)throw Error('Candidate render unavailable');
    plan=await prepPublic(doc,signal,true);
   }else plan=await prepPublic(doc,signal);
   if(signal.aborted)return;
   if(!pop){history.replaceState(state(),'',current.href);history.pushState({icPartial:true,icScroll:0},'',url.href);}
   current=url;currentGroup=group(url);document.title=doc.title;
   if(mount)installCandidate(mount,plan);else await startPublic(doc,plan,signal);
   normalizeLearningLinks();
   if(signal.aborted)return;
   resetFocus(url,scroll);
   history.replaceState(state(),'',url.href);
  }catch(error){
   if(!signal.aborted){console.warn('Content navigation fallback',error);if(pop)location.replace(url.href);else location.assign(url.href);}
  }finally{
   if(controller===task){controller=null;document.documentElement.classList.remove('ic-loading');}
  }
 }
 document.addEventListener('click',event=>{
  if(document.documentElement.hasAttribute('data-ic-loading')||event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const anchor=event.target.closest('a[href]');
  if(!anchor||anchor.closest('[data-shared-navbar]')||anchor.hasAttribute('download')||(anchor.target&&anchor.target!=='_self')||anchor.relList.contains('external'))return;
  const url=canonicalLearning(new URL(anchor.href,location.href));
  if(!group(url)||url.searchParams.get('from')==='public-track'||(url.pathname===current.pathname&&url.search===current.search))return;
  if(candidate.has(current.pathname)&&!document.querySelector('.candidate-source'))return;
  event.preventDefault();navigate(url);
 });
 addEventListener('popstate',event=>{
  const url=new URL(location.href);
  if(document.documentElement.hasAttribute('data-ic-loading')){location.reload();return;}
  if(url.pathname===current.pathname&&url.search===current.search){current=url;return;}
  if(!group(url)||!event.state?.icPartial){location.reload();return;}
  navigate(url,true,event.state.icScroll||0);
 });
})();
