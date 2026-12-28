(() => {
 const start=signal=>{
  const key=location.pathname.match(/^\/v2-static\/public-guides\/([a-z0-9-]+\/[a-z0-9-]+)\.html$/)?.[1];
  if(!key)return;
  const roots=[...document.querySelectorAll('[data-export-mode]')];
  if(!roots.length){const lesson=document.querySelector('#public-lesson')||document.querySelector('main');if(lesson)roots.push(lesson);}
  const controls=[];
  for(const root of roots){
   const existing=[...root.querySelectorAll('a[href^="/login?guide="]')].filter(a=>a.href.includes(key));
   if(existing.length){for(const anchor of existing)controls.push(anchor);continue;}
   const container=root.querySelector('main')||root;
   const existingPractice=root.querySelector('a[href^="/topic-interview?topic="]');
   if(existingPractice){
    const save=document.createElement('a');save.className='public-guide-save';save.href='/login?guide='+key;save.textContent='Save topic';
    existingPractice.after(save);controls.push(save);continue;
   }
   const section=document.createElement('section');section.className="public-guide-actions";
   section.setAttribute('aria-label','Save and practice this topic');
   const copy=document.createElement('div'),heading=document.createElement('h2'),note=document.createElement('p');
   heading.textContent='Ready to practice this topic?';note.textContent='Read freely. Sign in only to save your progress or start a voice interview.';
   copy.append(heading,note);
   const actions=document.createElement('div');actions.className="public-guide-actions-row";
   const save=document.createElement('a');save.className="public-guide-save";save.href="/login?guide="+key;save.textContent="Save topic";
   const practice=document.createElement('a');practice.className="public-guide-practice";practice.href="/topic-interview?topic="+key;practice.textContent="Practice topic";
   actions.append(save,practice);section.append(copy,actions);
   // Keep original reference content; add the CTA below its introductory section in regular guide readers.
   if(roots.length===1&&container.firstElementChild)container.firstElementChild.after(section);
   else container.append(section);
   controls.push(save);
  }
  controls.push(...document.querySelectorAll("a[data-public-bookmark-icon]"));
  if(!controls.length)return;
  let saved=false,busy=false,authenticated=false;
  const buttons=[];
  const paint=()=>{for(const b of buttons){b.setAttribute('aria-pressed',String(saved));if(b.hasAttribute('data-public-bookmark-icon')){
   b.setAttribute('aria-label',saved?'Remove saved topic':'Save topic');b.title=saved?'Saved topic':'Save topic';
   b.querySelector('svg')?.classList.toggle('fill-current',saved);
  }else b.textContent=saved?'Saved topic':'Save topic';b.disabled=busy;}};
  async function toggle(){
   if(busy||!authenticated||signal.aborted)return;
   busy=true;paint();
   try{
    const res=await fetch('/api/v1/learning-state/guides/'+key,{method:'PUT',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:!saved})});
    if(signal.aborted)return;
    if(res.status===401){location.assign('/login?guide='+key);return;}
    if(!res.ok)throw Error();
    saved=!saved;
   }catch{if(!signal.aborted)for(const b of buttons)b.title='Could not change bookmark; try again.';}
   finally{busy=false;paint();}
  }
  async function hydrate(){
   try{
    const res=await fetch('/saved-topics',{credentials:'same-origin',redirect:'manual',cache:'no-store',signal});
    if(!res.ok||signal.aborted)return;
    const html=new DOMParser().parseFromString(await res.text(),'text/html');
    if(!html.querySelector('.saved-guides,.saved-topic-filters'))return;
    authenticated=true;
    saved=[...html.querySelectorAll('button.bookmark[aria-pressed="true"]')].some(b=>b.dataset.key===key);
    for(const a of controls){
     const b=document.createElement('button');b.type='button';b.className=a.className+' public-guide-save';b.dataset.publicBookmark=key;
     if(a.hasAttribute('data-public-bookmark-icon')){b.setAttribute('data-public-bookmark-icon','');b.append(...a.childNodes);b.setAttribute('aria-label','Save topic');}
     b.addEventListener('click',toggle,{signal});a.replaceWith(b);buttons.push(b);
    }
    paint();
    const visible=buttons.find(b=>!b.hasAttribute('data-public-bookmark-icon'));
    if(visible&&!document.querySelector('[data-saved-topics-entry]')){
     const entry=document.createElement('a');entry.href='/saved-topics';entry.textContent='My saved topics';entry.className='public-guide-save';entry.dataset.savedTopicsEntry='';visible.after(entry);
    }
    if(location.hash==='#bookmark')buttons.find(b=>b.getClientRects().length)?.focus();
   }catch{}
  }
  hydrate();
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set('/v2-static/public-guide-access.js',start);
 if(!document.documentElement.hasAttribute('data-ic-loading')){
  const scope=window.ICPageScope ||= new AbortController();start(scope.signal);
 }
})();
