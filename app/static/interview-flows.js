(() => {
 const start=signal=>{
  const form=document.querySelector('#setup-form'),report=document.querySelector('.demo-review');
  const root=form||report;if(!root)return;
  const topic=root.dataset.topic||'';
  const isTopic=/^[a-z0-9-]+\/[a-z0-9-]+$/.test(topic);
  const body=document.body;
  body.dataset.interviewFlow=isTopic?'topic':'role';
  const tag=(name,value,cls)=>{const node=document.createElement(name);if(value)node.textContent=value;if(cls)node.className=cls;return node;};
  const link=(text,href,cls='flow-link')=>{const a=tag('a',text,cls);a.href=href;return a;};
  const guide='/v2-static/public-guides/'+topic+'.html';
  if(isTopic){
   const header=tag('header',undefined,'topic-flow-header');
   const brand=link('InterviewCrest','/','topic-flow-brand');
   const crumb=tag('nav',undefined,'topic-flow-breadcrumb');crumb.setAttribute('aria-label','Topic interview navigation');
   crumb.append(link('Learning Hub','/learning-introduction'),tag('span','/'),link('Study guide',guide),tag('span','/'),tag('strong',report?'Topic Report':'Topic Interview'));
   const actions=tag('div',undefined,'topic-flow-actions');actions.append(link('Back to workspace','/topic-interview?topic='+topic),link('Back to guide',guide),link('My Topic Reports','/topic-interview/history'));
   header.append(brand,crumb,actions);
   if(report)document.querySelector('.ic-report-page')?.prepend(header);else body.prepend(header);
   document.title=(report?'Topic Interview Report':'Topic Interview Setup')+' | InterviewCrest';
   if(form){
    for(const a of form.querySelectorAll('a[href^="/learning-hub/"]'))a.href=guide;
    const title=form.querySelector('.setup-title');
    if(title)title.setAttribute('aria-label','Topic interview: '+title.textContent);
    const format=[...form.querySelectorAll('section.auth-card')].find(s=>s.querySelector('h2')?.textContent==='Interview format');
    const notes=format?.querySelector('.note');
    if(notes)notes.textContent='Listen to each question and speak your answer. Local recognition submits after three seconds of silence; you can also use Submit & next.';
   }
   if(report){
    for(const a of report.querySelectorAll('a[href="/interview/history"],a[href="/interview/history?kind=role"],a[href="/role-interview/history"]')){a.href='/topic-interview/history';a.textContent='My Topic Reports';}
    const retry=report.querySelector('.ic-report-retry');
    if(retry)retry.append(link('Back to study guide',guide),link('Topic progress','/topic-interview/progress'));
   }
  }else{
   document.title=(report?'Role Interview Report':'Role-Based Interview Workspace')+' | InterviewCrest';
   if(form){
    const bar=document.querySelector('.ic-bar strong');if(bar)bar.textContent='Role-Based Interview';
    const heading=form.querySelector('.setup-title');if(heading)heading.textContent='Choose your target role';
    const intro=tag('section',undefined,'role-flow-intro');
    const copy=tag('div');
    copy.append(tag('p','CANDIDATE WORKSPACE','eyebrow'),tag('h2','Role-Based Interview'),tag('p','Choose your target role, review its three preparation topics, select experience level, then check your devices and start the role interview. Your report stays in this private workspace.'));
    const sequence=tag('ol',undefined,'role-flow-steps');
    for(const [i,text] of ['Choose role','Review skills','Check devices','Practice & report'].entries()){const li=tag('li');li.append(tag('span',String(i+1)),tag('strong',text));sequence.append(li);}
    intro.append(copy,sequence);form.before(intro);
   }
   if(report){
    for(const header of document.querySelectorAll('.ic-report-desktop-header,.ic-report-mobile-header')){
     for(const t of header.querySelectorAll('span,strong'))if(t.childElementCount===0&&/Evaluation (?:& Behavioral )?Report/i.test(t.textContent))t.textContent='Role Interview Report';
    }
   }
  }
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set('/v2-static/interview-flows.js',start);
 if(!document.documentElement.hasAttribute('data-ic-loading')){
  const scope=window.ICPageScope ||= new AbortController();start(scope.signal);
 }
})();
