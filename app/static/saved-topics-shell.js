(() => {
 const start=()=>{
  if(location.pathname!=="/saved-topics")return;
  document.body.classList.add("public-saved-topics");
  const header=document.createElement("header");header.className="public-saved-header";
  const brand=document.createElement("a");brand.href="/learning-introduction";brand.textContent="Learning Hub";
  const title=document.createElement("strong");title.textContent="My Saved Topics";
  const reports=document.createElement("a");reports.href="/topic-interview/history";reports.textContent="My Topic Reports";
  header.append(brand,title,reports);document.body.prepend(header);
  for(const a of document.querySelectorAll('main a[href="/interview/setup"]')){a.href="/learning-introduction";a.textContent="Find a topic";}
 };
 const registry=window.ICPageInitializers ||= new Map();registry.set("/v2-static/saved-topics-shell.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading"))start();
})();