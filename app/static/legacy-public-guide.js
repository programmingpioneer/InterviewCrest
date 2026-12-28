(() => {
 const guides=new Set(["behavioral/collaboration", "behavioral/conflict-resolution", "behavioral/ownership", "behavioral/star-examples", "data-science-ai/data-manipulation", "data-science-ai/joins", "data-science-ai/queries", "hr-general/strengths-and-weaknesses", "software-engineering/abstraction", "software-engineering/classes-and-objects", "software-engineering/encapsulation", "software-engineering/inheritance", "software-engineering/polymorphism", "software-engineering/python", "software-engineering/relational-databases", "software-engineering/sql", "software-engineering/stacks-and-queues", "software-engineering/testing", "software-engineering/transactions", "software-engineering/version-control", "web-development/accessibility", "web-development/html-and-css", "web-development/http-and-apis", "web-development/javascript"]);
 const tracks=new Set(["behavioral", "cybersecurity", "data-science-ai", "hr-general", "software-engineering", "university-admission", "web-development"]);
 function publicURL(value){
  const url=new URL(value,location.origin);
  if(url.origin!==location.origin)return value;
  if(url.pathname==='/learning-hub')return '/learning-introduction';
  if(url.pathname==='/v2-static/learning-stitch/software-engineering-category.html')return '/v2-static/public-tracks/software-engineering.html';
  if(url.pathname.startsWith('/learning-hub/')){
   const key=url.pathname.slice('/learning-hub/'.length);
   if(guides.has(key))return '/v2-static/public-guides/'+key+'.html'+url.hash;
   const track=key.split('/')[0];
   return tracks.has(track)?'/v2-static/public-tracks/'+track+'.html':'/learning-introduction';
  }
  return value;
 }
 const destination=publicURL(location.href);
 if(destination!==location.href){
  location.replace(destination);
  return;
 }
 const registry=window.ICPageInitializers ||= new Map();
 registry.set('/v2-static/legacy-public-guide.js',()=>{});
})();