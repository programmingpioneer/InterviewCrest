(() => {
 const start=signal=>{
  const page=document.querySelector('.ic15-public-guide'),main=document.querySelector('.ic15-main');
  if(!page||!main)return;
  const views=[...main.querySelectorAll('[data-ic15-tab]')];
  const search=main.querySelector('[data-ic15-search]'),chapters=[...main.querySelectorAll('.ic15-course-chapter')];
  const initial=new Map(chapters.map(c=>[c,c.open]));
  function setPane(pane,scroll=false){
   page.dataset.ic15Pane=pane;
   for(const b of views){b.setAttribute('aria-pressed',String(b.dataset.ic15Tab===pane));}
   if(scroll)main.scrollIntoView({block:'start',behavior:'instant'});
  }
  views.forEach(b=>b.addEventListener('click',()=>setPane(b.dataset.ic15Tab,true),{signal}));
  setPane('lesson');
  search?.addEventListener('input',()=>{
   const q=search.value.trim().toLowerCase();let n=0;
   for(const c of chapters){
    let count=0;
    const title=c.querySelector('summary').textContent.toLowerCase();
    for(const a of c.querySelectorAll('a')){a.hidden=!(title+' '+a.textContent.toLowerCase()).includes(q);if(!a.hidden)count++;}
    c.hidden=!count;c.open=q?count>0:initial.get(c);n+=count;
   }
   const empty=main.querySelector('[data-ic15-empty]');if(empty)empty.hidden=n>0;
  },{signal});
  for(const a of main.querySelectorAll('a[href^="#"]'))a.addEventListener('click',()=>{
   const id=a.getAttribute('href').slice(1);
   if(id&&document.getElementById(id)?.closest('#public-lesson'))setPane('lesson');
  },{signal});
  for(const b of main.querySelectorAll('[data-ic15-share]'))b.addEventListener('click',async()=>{
   try{await navigator.clipboard.writeText(location.href);b.textContent='Link copied';}catch{b.textContent='Copy the page URL';}
  },{signal});
  for(const b of main.querySelectorAll('[data-ic15-copy]'))b.addEventListener('click',async()=>{
   const pre=b.closest('#worked-example')?.querySelector('pre');if(!pre)return;
   const text=(pre.querySelector('code')||pre).innerText.replace(/^\s*\d+\s?/gm,'');
   try{await navigator.clipboard.writeText(text);b.textContent='Copied';}catch{b.textContent='Select code to copy';}
  },{signal});
  for(const b of main.querySelectorAll('[data-ic15-quick]'))b.addEventListener('click',()=>{
   const output=main.querySelector('[data-ic15-quick-status]');if(!output)return;
   const good=b.dataset.ic15Quick==='0';
   output.textContent=good?'Correct. Initialize a separate list for each instance; changing cart A must leave cart B empty.':'Not quite. Compare each cart’s instance state rather than its class name or a shared list.';
   output.setAttribute('role','status');output.hidden=false;
   for(const button of main.querySelectorAll('[data-ic15-quick]'))button.setAttribute('aria-pressed',String(button===b));
  },{signal});
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set('/v2-static/ic15-public-guide.js',start);
 if(!document.documentElement.hasAttribute('data-ic-loading')){
  const scope=window.ICPageScope ||= new AbortController();start(scope.signal);
 }
})();
