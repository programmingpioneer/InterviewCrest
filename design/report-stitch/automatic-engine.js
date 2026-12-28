(function(global){
 'use strict';
 const normalize=s=>String(s||'').normalize('NFKC').toLowerCase().replace(/[’‘]/g,"'").replace(/\s+/g,' ').trim();
 const words=s=>(normalize(s).match(/[a-z0-9]+/g)||[]);
 const safeTerm=term=>{
  const t=normalize(term);
  const parts=t.split('.*').map(p=>[...p].map(ch=>'\\^$.*+?()[]{}|'.includes(ch)?'\\'+ch:ch).join(''));
  return new RegExp('(?:^|[^a-z0-9])'+parts.join('.*?')+'[a-z]*(?=$|[^a-z0-9])','i');
 };
 const noAnswer=/^(?:i\s+(?:do not|don't|dont)\s+know|i\s+have\s+no\s+idea|no\s+idea|not\s+sure|sorry(?:,)?\s+i\s+(?:do not|don't)\s+know|pass|skip|idk)(?:[.!?,\s]|$)/i;
 function scoreAnswer(answer,rule,question){
  const clean=normalize(answer), expected=normalize(question);
  if(!rule||!Array.isArray(rule.checks)||!rule.checks.length)return null;
  const content=words(clean);
  const questionWords=new Set(words(expected));
  const echo=content.length>2&&content.every(w=>questionWords.has(w));
  const noEvidence=!clean||content.length<2||clean===expected||echo||(noAnswer.test(clean)&&content.length<=9);
  const checks=rule.checks.map(check=>{
   const match=noEvidence?null:check.terms.find(term=>safeTerm(term).test(clean));
   return {label:check.label,detected:Boolean(match),evidence:match||''};
  });
  const matched=checks.filter(c=>c.detected).length;
  return {checks,matched,total:checks.length,score:Math.round(matched*100/checks.length),noEvidence};
 }
 function lookup(slug,index,role,question){
  const item=DATA[slug];if(!item)return null;
  const actual=normalize(question);
  const spec=role?item.role:item.topic[index];
  if(!spec)return null;
  const expected=normalize(spec.question);
  if(role?(actual===expected||actual.endsWith(expected)):actual===expected)return spec;
  return null;
 }
 const api={scoreAnswer,lookup,version:'reference-coverage-v1'};
 if(typeof module!=='undefined')module.exports=api;
 global.ICAutoRubrics=api;
 if(typeof window!=='undefined'){const registry=window.ICPageInitializers ||= new Map();registry.set('/v2-static/automatic-rubrics.js',()=>{});}
})(globalThis);
