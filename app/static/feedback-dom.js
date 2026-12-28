/* Patch server-rendered feedback without replacing the reading surface or tab controls.
   Only trusted same-origin report fragments enter this function; never execute scripts. */
(() => {
  "use strict";
  const key = el=>el.nodeType===1?[el.localName,el.id||"",el.getAttribute("data-report-tab")||"",el.getAttribute("data-report-panel")||""].join("|"):String(el.nodeType);
  const localAttrs=new Set(["data-ready","data-ic-claim-ready","data-ic-motion","data-ic-motion-side"]);
  const selectedAttr=(el,n)=> (n==="aria-pressed"&&(el.hasAttribute("data-report-tab")||["tab-original","tab-rewrite"].includes(el.id)))||
    (n==="hidden"&&(el.hasAttribute("data-report-panel")||["panel-original","panel-rewrite"].includes(el.id)));
  const preserve=(el,n)=>localAttrs.has(n)||selectedAttr(el,n)||(n==="open"&&el.localName==="details"&&(el.hasAttribute("data-report-question")||el.hasAttribute("data-report-disclosure")));
  function patch(target,source){
    if(key(target)!==key(source)){target.replaceWith(source.cloneNode(true));return}
    if(target.nodeType!==1){if(target.nodeValue!==source.nodeValue)target.nodeValue=source.nodeValue;return}
    for(const attr of [...target.attributes])if(!preserve(target,attr.name)&&!source.hasAttribute(attr.name))target.removeAttribute(attr.name);
    for(const attr of source.attributes)if(!preserve(target,attr.name)&&target.getAttribute(attr.name)!==attr.value)target.setAttribute(attr.name,attr.value);
    // Most changes are a text node or a new evidence paragraph. Keep identical
    // nodes in place, particularly the candidate's transcript and tab controls.
    const incoming=[...source.childNodes];
    for(let i=0;i<incoming.length;i++){
      const old=target.childNodes[i],fresh=incoming[i];
      if(!old){target.append(fresh.cloneNode(true));continue}
      if(old.isEqualNode(fresh))continue;
      patch(old,fresh);
    }
    while(target.childNodes.length>incoming.length)target.lastChild.remove();
  }
  window.ICPatchFeedback=(target,source)=>{
    if(!target||!source||key(target)!==key(source))return false;
    source.querySelectorAll("script").forEach(el=>el.remove());
    patch(target,source);
    return true;
  };
})();
