(()=>{
 const root=document.getElementById("articles-directory");if(!root)return;
 const search=root.querySelector("#article-search"),filters=[...root.querySelectorAll(".article-filter-btn")],cards=[...root.querySelectorAll("[data-article-slug]")];
 const feature=root.querySelector("#featured-story"),heading=root.querySelector("#article-feed-heading"),grid=root.querySelector("#articles-grid"),empty=root.querySelector("#articles-empty-state"),count=root.querySelector("#article-count-label");
 let topic="all";
 function apply(){
   const query=search.value.trim().toLowerCase();
   let shown=0,gridShown=0,featuredShown=false;
   for(const card of cards){
     const visible=(topic==="all"||card.dataset.topic===topic)&&card.textContent.toLowerCase().includes(query);
     card.hidden=!visible;
     if(visible){shown++;if(card.dataset.articleSlug==="star")featuredShown=true;else gridShown++;}
   }
   feature.hidden=!featuredShown;heading.hidden=!gridShown;grid.hidden=!gridShown;empty.hidden=shown!==0;
   count.textContent=shown===cards.length?shown+" articles":shown+" of "+cards.length+" articles";
   filters.forEach(btn=>btn.setAttribute("aria-pressed",String(btn.dataset.topic===topic)));
 }
 filters.forEach(btn=>btn.addEventListener("click",()=>{topic=btn.dataset.topic;apply()}));
 search.addEventListener("input",apply);
 root.querySelector("#article-reset").addEventListener("click",()=>{topic="all";search.value="";apply();search.focus()});
 apply();
})();
