/* Preserve only known same-origin learning/role intent through account creation. */
(() => {
 const params=new URLSearchParams(location.search),query=new URLSearchParams();
 if(params.get("view")==="guest-report"&&/^[0-9a-f]{32}$/.test(params.get("id")||"")){
  query.set("view","guest-report");query.set("id",params.get("id"));
 }
 for(const key of ['topic','guide']){
  if(query.size)break;
  const value=params.get(key)||"";
  if(/^[a-z0-9-]+\/[a-z0-9-]+$/.test(value)){query.set(key,value);break;}
 }
 if(!query.size&&['role','topic','guest-history'].includes(params.get('view')))query.set('view',params.get('view'));
 if(!query.size&&['history','progress','report','room'].includes(params.get('view'))&&['topic','role'].includes(params.get('kind'))){
  const view=params.get('view'),id=params.get('id')||"";
  if(['history','progress'].includes(view)||/^[1-9][0-9]{0,9}$/.test(id)){
   query.set('view',view);query.set('kind',params.get('kind'));if(view==='report'||view==='room')query.set('id',id);
  }
 }
 const suffix=query.size?'?'+query.toString():'';
 window.ICAuthIntent=suffix;
 if(!suffix)return;
 for(const a of document.querySelectorAll('a[href="/login"],a[href="/register"],a[href="/verify-email"]'))a.setAttribute('href',a.getAttribute('href')+suffix);
})();
