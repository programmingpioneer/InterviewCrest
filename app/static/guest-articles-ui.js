(() => {
 const start=()=>{
 const root=document.querySelector(".ic-article-page");if(!root)return;
 const get=id=>document.getElementById(id);
 const search=get("article-search");
 if(search){
  let cat="all";const cards=[...root.querySelectorAll(".article-card")],chips=[...root.querySelectorAll(".cat-chip")];
  function filter(){const q=search.value.trim().toLowerCase();let count=0;for(const card of cards){card.hidden=!(cat==="all"||card.dataset.cat===cat)||!card.textContent.toLowerCase().includes(q);if(!card.hidden)count++}
   get("ic-article-empty").hidden=!!count;get("ic-article-results").textContent=count+" of "+cards.length+" guides";
   chips.forEach(chip=>chip.setAttribute("aria-pressed",String(chip.dataset.cat===cat)));
  }
  search.addEventListener("input",filter);chips.forEach(chip=>chip.addEventListener("click",()=>{cat=chip.dataset.cat;filter()}));filter();return;
 }

 const examples={
  caching:{heading:"Singleflight Cache-Aside Pattern",file:"cache_singleflight.ts",code:[
   "// Illustrative in-process coalescing; redis and load are injected.",
   "const inflight = new Map<string, Promise<unknown>>();",
   "async function getWithCoalesce<T>(key: string, load: () => Promise<T>): Promise<T> {",
   "  const cached = await redis.get(key);",
   "  if (cached !== null) return JSON.parse(cached) as T;",
   "  const current = inflight.get(key);",
   "  if (current) return current as Promise<T>;",
   "  const promise = load().then(async value => {",
   "    await redis.set(key, JSON.stringify(value), { EX: 60 + Math.floor(Math.random() * 10) });",
   "    return value;",
   "  }).finally(() => inflight.delete(key));",
   "  inflight.set(key, promise);",
   "  return promise;",
   "}"
  ]},
  bottlenecks:{heading:"Fixing an N+1 Query Bottleneck",file:"batch_loader.ts",code:[
   "// Illustrative ORM pattern; select the fields you actually need.",
   "const orders = await db.order.findMany({ take: 50 });",
   "const ids = [...new Set(orders.map(order => order.userId))];",
   "const users = await db.user.findMany({ where: { id: { in: ids } } });",
   "const usersById = new Map(users.map(user => [user.id, user]));",
   "const result = orders.map(order => ({",
   "  ...order, user: usersById.get(order.userId) ?? null",
   "}));",
   "// Compare query count and latency with the original request."
  ]},
  encapsulation:{heading:"Enforcing Invariants in Practice",file:"BankAccount.ts",code:[
   "class BankAccount {",
   "  #balanceInCents = 0;",
   "  deposit(cents: number): void {",
   "    if (!Number.isSafeInteger(cents) || cents <= 0)",
   "      throw new Error('Deposit must be positive integer cents');",
   "    const next = this.#balanceInCents + cents;",
   "    if (!Number.isSafeInteger(next)) throw new Error('Balance out of range');",
   "    this.#balanceInCents = next;",
   "  }",
   "  get balance(): number { return this.#balanceInCents; }",
   "}",
   "const account = new BankAccount();",
   "account.deposit(150);",
   "// account.deposit(-1) rejects invalid input."
  ]}
 };
 const example=examples[root.dataset.topic];
 if(example){
  get("topic-example-heading").textContent=example.heading;
  get("code-filename").textContent=example.file;
  get("code-block").querySelector("code").textContent=example.code.join("\n");
  get("pub-output").textContent="Illustrative code, not executed here. Review the checklist for the interview answer.";
 }
 root.dataset.readerView="lesson";
 function view(which){root.dataset.readerView=which;root.querySelectorAll("[data-reader-view]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.readerView===which)))}
 root.querySelectorAll("[data-reader-view]").forEach(b=>b.addEventListener("click",()=>view(b.dataset.readerView)));
 const topicSearch=get("topic-search");topicSearch.addEventListener("input",()=>{const q=topicSearch.value.toLowerCase().trim();let total=0;for(const group of root.querySelectorAll(".ic-topic-group")){let visible=0;for(const link of group.querySelectorAll("a")){link.hidden=!link.textContent.toLowerCase().includes(q);if(!link.hidden)visible++}group.hidden=!visible;total+=visible}get("ic-topic-empty").hidden=!!total});
 for(const id of ["prev-topic-btn","next-topic-btn"]){const a=get(id);if(a.getAttribute("href")==="#"){a.setAttribute("aria-disabled","true");a.tabIndex=-1;a.addEventListener("click",e=>e.preventDefault())}}
 const like=get("like-btn"),label=get("like-count");let helpful=false;try{helpful=localStorage.getItem("ic-helpful:"+root.dataset.topic)==="yes"}catch{}
 function likeRender(){like.setAttribute("aria-pressed",String(helpful));label.textContent=helpful?"Helpful ✓":"Helpful"}
 like.addEventListener("click",()=>{helpful=!helpful;try{localStorage.setItem("ic-helpful:"+root.dataset.topic,helpful?"yes":"no")}catch{}likeRender()});likeRender();
 const share=get("share-btn");share.addEventListener("click",async()=>{try{if(navigator.share){await navigator.share({title:get("topic-title").textContent,url:location.href})}else{await navigator.clipboard.writeText(location.href);get("share-label").textContent="Link copied"}}catch{get("share-label").textContent="Share unavailable"}});
 const copy=get("copy-btn");copy.addEventListener("click",async()=>{try{await navigator.clipboard.writeText(get("code-block").textContent);copy.textContent="Copied"}catch{copy.textContent="Copy unavailable"}});
 const check=get("run-btn"),list=get("ic-blueprint-checklist");check.addEventListener("click",()=>{list.hidden=!list.hidden;check.setAttribute("aria-expanded",String(!list.hidden));get("pub-output").textContent=list.hidden?(example?"Illustrative code, not executed here. Review the checklist.":"Check your response against the key points below."):"Use this checklist to review your own answer; no automatic score is assigned."});
 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/guest-articles-ui.js",start);
 if(!document.currentScript?.dataset.icModule&&!document.documentElement.hasAttribute("data-ic-loading"))start();
})();
