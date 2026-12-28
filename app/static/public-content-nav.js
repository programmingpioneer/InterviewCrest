(() => {
  "use strict";
  if (window.ICPublicNavigation) return;
  const routes = new Set(["/","/features","/how-it-works","/articles","/help","/privacy","/terms","/cookies","/contact","/about","/interview/permissions","/interview/devices",
    ...["star","conflict","caching","bottlenecks","encapsulation","common-mistakes","clear-wording","improve-your-answer"].map(slug=>"/articles/"+slug)]);
  // Signed-in history/progress have the same read-only shell. Never mix
  // public and account documents, and always recheck authorization on fetch.
  const accountRoutes=new Set(["/guest/history","/my-progress"]);
  const group=u=>u.origin!==location.origin?"":routes.has(u.pathname)?"public":accountRoutes.has(u.pathname)?"account":"";
  const initialGroup=group(new URL(location.href));
  const allowed = u => Boolean(initialGroup)&&group(u)===initialGroup;
  if (!allowed(new URL(location.href)) || !document.querySelector("body > [data-shared-navbar]") || !document.getElementById("main")) return;
  window.ICPublicNavigation=true;
  const scripts=new Set(["guest-landing.js","guest-articles-ui.js","help-search.js","account-workspace.js","stitch-history.js"]);
  const approvedStyles=new Set(["account-workspace.css","stitch-history.css","stitch-history-tailwind.css","candidate-pages.css","crest-motion.css","guest-articles-stitch.css","guest-landing.css","guest.css","interviewcrest-theme.css","shared-nav.css","stitch-navbar-popover.css","mobile-nav.css","stitch-loading.css","stitch-type-scale.css","stitch-fonts.css","stitch-public.css","stitch.css","ic-guided-tour.css"].map(name=>"/v2-static/"+name));
  const shellScripts=new Set(["guest.js","shared-nav.js","public-content-nav.js","public-nav.js","partial-navigation.js","feedback-dom.js","stitch-loading.js","ic-guided-tour.js"]);
  let current=new URL(location.href), task=null, scrollTimer=0;
  const state=(y=scrollY)=>({...history.state,icPublic:true,icScroll:y});
  history.replaceState(state(),"",current.href);
  history.scrollRestoration="manual";
  addEventListener("scroll",()=>{clearTimeout(scrollTimer);scrollTimer=setTimeout(()=>{if(!task&&location.href===current.href)history.replaceState(state(),"",current.href)},100)},{passive:true});
  const localAsset=(raw,extension)=>{
    const url=new URL(raw,current.origin);
    if(url.origin!==current.origin||!url.pathname.startsWith("/v2-static/")||!url.pathname.endsWith(extension))throw Error("Unsupported asset");
    return url;
  };
  const styles=doc=>[...doc.querySelectorAll('link[rel="stylesheet"]')];
  const stageStyle=(href,signal,staged)=>new Promise((resolve,reject)=>{
    const link=document.createElement("link");link.rel="stylesheet";link.href=href;link.media="print";staged.push(link);
    const cancel=()=>{link.remove();reject(new DOMException("Cancelled","AbortError"))};
    signal.addEventListener("abort",cancel,{once:true});
    link.onload=()=>{signal.removeEventListener("abort",cancel);resolve(link)};
    link.onerror=()=>{signal.removeEventListener("abort",cancel);link.remove();reject(Error("Styles unavailable"))};
    document.head.append(link);
  });
  function syncMetadata(doc){
    document.title=doc.title;
    const selectors=['meta[name="description"]','meta[name="robots"]','link[rel="canonical"]','meta[property^="og:"]'];
    for(const selector of selectors){document.head.querySelectorAll(selector).forEach(n=>n.remove());const nodes=doc.head.querySelectorAll(selector);for(const n of nodes)document.head.append(n.cloneNode(true));}
  }
  function setFocus(url,restore){
    let anchor=null;
    if(url.hash){try{const hash=decodeURIComponent(url.hash.slice(1)).replace(/^(?:desktop|mobile)-/,"");anchor=document.getElementById(hash)||document.getElementById(decodeURIComponent(url.hash.slice(1)))}catch{}}
    if(anchor){anchor.setAttribute("tabindex","-1");anchor.focus({preventScroll:true});anchor.scrollIntoView({block:"start",behavior:"instant"});return}
    const main=document.getElementById("main");main?.setAttribute("tabindex","-1");main?.focus({preventScroll:true});window.scrollTo({top:restore||0,behavior:"instant"});
  }
  async function runModule(url,signal){
    const key=url.pathname;
    const registry=window.ICPageInitializers ||= new Map();
    if(!registry.has(key)){
      await new Promise((resolve,reject)=>{
        const tag=document.createElement("script");tag.src=url.href;tag.dataset.icModule="true";
        tag.onload=()=>{tag.remove();resolve()};tag.onerror=()=>{tag.remove();reject(Error("Page control unavailable"))};
        document.body.append(tag);
      });
    }
    if(!signal.aborted)registry.get(key)?.(window.ICPageScope.signal);
  }
  async function navigate(url,{pop=false,restore=0}={}){
    task?.abort();
    const own=new AbortController(),signal=own.signal,staged=[];
    task=own;clearTimeout(scrollTimer);let committed=false,fetching=true;
    document.getElementById("main")?.setAttribute("aria-busy","true");
    document.documentElement.setAttribute("data-ic-loading","");
    try{
      const r=await fetch(url.pathname+url.search,{credentials:"same-origin",cache:"no-store",signal,headers:{Accept:"text/html"}});
      fetching=false;
      if(!r.ok||r.redirected||!r.headers.get("content-type")?.includes("text/html"))throw Error("Standard navigation required");
      const doc=new DOMParser().parseFromString(await r.text(),"text/html"),next=doc.getElementById("main"),header=doc.querySelector("body > [data-shared-navbar]");
      if(!next||!header||doc.body.className!==document.body.className||header.className!==document.querySelector("body > [data-shared-navbar]")?.className)throw Error("Unrecognized public page");
      const modules=[];
      for(const script of doc.querySelectorAll("script")){
        if(!script.hasAttribute("src")){if(script.textContent.trim())throw Error("Unsupported inline script");continue}
        const asset=localAsset(script.getAttribute("src"),".js"),name=asset.pathname.split("/").pop();
        if(scripts.has(name)){if(!modules.some(m=>m.href===asset.href))modules.push(asset)}
        else if(!shellScripts.has(name))throw Error("Unsupported page script");
      }
      const urls=[...new Set(styles(doc).map(l=>localAsset(l.getAttribute("href"),".css").href))];
      if(urls.some(href=>!approvedStyles.has(new URL(href).pathname)))throw Error("Unsupported page style");
      const old=styles(document).filter(l=>l.media!=="print"||l.dataset.icPublicActive==="true");
      const existing=new Map(old.map(l=>[l.href,l]));
      const loaded=await Promise.all(urls.map(href=>existing.get(href)||stageStyle(href,signal,staged)));
      if(signal.aborted)return;
      if(!pop){history.replaceState(state(),"",current.href);history.pushState({icPublic:true,icScroll:0},"",url.href)}
      current=url;committed=true;
      window.dispatchEvent(new Event("ic:public-unmount"));
      window.ICPageScope?.abort();window.ICPageScope=new AbortController();
      // CSS is ready before any visible changes. Keep it in incoming cascade order.
      for(const link of loaded){link.media="all";link.dataset.icPublicActive="true";document.head.append(link)}
      for(const link of old)if(!loaded.includes(link))link.remove();
      next.querySelectorAll("script,link[rel=stylesheet]").forEach(e=>e.remove());
      document.body.className=doc.body.className;
      const oldSkip=document.querySelector('body > a[href="#main"]'),newSkip=doc.querySelector('body > a[href="#main"]');
      if(oldSkip&&newSkip)oldSkip.className=newSkip.className;
      const oldFooter=document.querySelector("body > footer"),newFooter=doc.querySelector("body > footer");
      if(oldFooter&&newFooter&&!oldFooter.isEqualNode(newFooter))oldFooter.replaceWith(newFooter);
      document.getElementById("main").replaceWith(next);
      syncMetadata(doc);
      for(const module of modules){if(signal.aborted)return;await runModule(module,signal)}
      if(signal.aborted)return;
      setFocus(url,restore);
      window.dispatchEvent(new Event("ic:public-mounted"));
      history.replaceState(state(),"",url.href);
    }catch(error){
      if(!signal.aborted){
        if(fetching&&(!navigator.onLine||error instanceof TypeError)){
          // Keep the loaded page instead of replacing it with a native network
          // error. Connection retry is a health GET, never a replay of a write.
          if(pop)history.replaceState(state(),"",current.href);
          window.ICSiteStatus?.check();
        }else{console.warn("Public navigation fallback",error.message);if(pop||committed)location.replace(url.href);else location.assign(url.href)}
      }
    }finally{
      for(const link of staged)if(link.dataset.icPublicActive!=="true")link.remove();
      if(task===own){task=null;document.documentElement.removeAttribute("data-ic-loading");document.getElementById("main")?.removeAttribute("aria-busy")}
    }
  }
  document.addEventListener("click",event=>{
    if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const a=event.target.closest("a[href]");if(!a||a.download||a.hasAttribute("download")||(a.target&&a.target!=="_self")||a.relList.contains("external"))return;
    const u=new URL(a.href,location.href);
    if(!allowed(u)||(u.pathname===current.pathname&&u.search===current.search))return;
    event.preventDefault();navigate(u);
  });
  addEventListener("hashchange",()=>{if(!task&&location.pathname===current.pathname&&location.search===current.search){current=new URL(location.href);history.replaceState(state(),"",current.href)}});
  addEventListener("popstate",event=>{
    const u=new URL(location.href);
    if(!allowed(u)){location.reload();return}
    if(u.pathname===current.pathname&&u.search===current.search){current=u;return}
    navigate(u,{pop:true,restore:event.state?.icScroll||0});
  });
})();
