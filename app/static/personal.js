(() => {
 const start = (signal) => {

"use strict";
const root = document.querySelector(".personal");
if(root?.dataset.view==="progress")return;
const reader = document.querySelector("#question-list");
const base = "/api/v1/learning-state";
function node(tag, text, css) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (css) item.className = css;
    return item;
}
function link(label, href) {
    const a = node("a", label, "study-link");
    a.href = href;
    return a;
}
function button(label, action) {
    const b = node("button", label, "button secondary");
    b.type = "button";
    b.addEventListener("click", action);
    return b;
}
async function api(path, change) {
    const options = {cache:"no-store", signal:AbortSignal.timeout(12000)};
    if (change) Object.assign(options, {
        method:"PUT", headers:{"Content-Type":"application/json"}, body:JSON.stringify(change)
    });
    const response = await fetch(base + path, options);
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
}
function errorText(e) {
    if (e.message === "401") return "Sign in to access your learning activity.";
    if (["409","404"].includes(e.message)) return "Question changed. Refresh to see the latest version.";
    if (e.message === "429") return "Too many updates. Try again in a minute.";
    return "Could not confirm your learning activity. Refresh to retry.";
}
function update(item, kind, enabled) {
    return api("/questions/" + item.id + "/" + kind, {enabled,version:item.version ?? 1});
}
function actions(article, item, state) {
    const row = node("div", "", "study-actions");
    const message = node("span", "", "note");
    message.setAttribute("role","status");
    const save = button("", () => toggle("saved"));
    const study = button("", () => toggle("studied"));
    function paint() {
        const done = state.studied_version === item.version;
        save.textContent = state.saved ? "Saved" : "Save question";
        study.textContent = done ? "Studied" : "Mark as studied";
        save.setAttribute("aria-pressed", String(state.saved));
        study.setAttribute("aria-pressed", String(done));
        message.textContent = state.studied_version && !done ? "Updated since you studied it" : "";
    }
    async function toggle(kind) {
        save.disabled = study.disabled = true;
        try {
            const enabled = kind === "saved" ? !state.saved : state.studied_version !== item.version;
            Object.assign(state, await update(item, kind, enabled));
            paint();
        } catch (e) {
            message.textContent = errorText(e);
            if (e.message === "401") message.append(link("Sign in","/login"));
        } finally { save.disabled = study.disabled = false; }
    }
    paint();
    row.append(save, study, message);
    article.append(row);
}
reader?.addEventListener("questionsready", async event => {
    const items = event.detail;
    const articles = Array.from(reader.children);
    const bar = node("div", "", "study-actions");
    reader.prepend(bar);
    try {
        const query = new URLSearchParams(items.map(item => ["ids",item.id]));
        const data = await api("/questions?" + query);
        if (!bar.isConnected) return;
        bar.append(link("My Progress","/my-progress"),link("Saved Questions","/saved-questions"));
        items.forEach((item,i) => actions(articles[i],item,data.items.find(s => s.id === item.id)));
    } catch (e) {
        if (e.message === "401") bar.append(link("Sign in to save and track questions","/login"));
        else bar.textContent = errorText(e);
    }
});
if (!root) return;
document.querySelector('.hub-nav a[href="' + location.pathname + '"]')?.setAttribute("aria-current","page");
const list = root.querySelector("#personal-list");
const status = root.querySelector("#personal-status");
const more = root.querySelector("#more");
const search = root.querySelector("#saved-search");
const saved = root.dataset.view === "saved";
let cursor = 0;
function empty() {
    if (search) { search.disabled = true; search.value = ""; }
    status.textContent = saved ? "No saved questions yet. Choose Save question in a topic to start your list." :
        "No reviewed questions are available yet. Study progress will appear here once questions are published.";
    list.replaceChildren(link("Explore Learning Hub","/learning-hub"));
}
function summary() {
    const query = search.value.trim().toLowerCase();
    search.disabled = !list.childElementCount;
    let matches = 0;
    for (const row of list.children) {
        row.hidden = !row.textContent.toLowerCase().includes(query);
        if (!row.hidden) matches++;
    }
    status.textContent = matches ? matches + " saved question" + (matches === 1 ? "" : "s") + " shown" :
        "No matching saved questions among the loaded results.";
}
search?.addEventListener("input",summary);
function entry(item) {
    const row = node("article","","study-row");
    const copy = node("div");
    const controls = node("div","","study-actions");
    row.append(copy,controls);
    if (item.available !== false) {
        const path = "/learning-hub/" + encodeURIComponent(item.category) + "/" + encodeURIComponent(item.topic);
        const label = saved ? [item.category,item.topic,item.difficulty].join(" / ").replaceAll("-"," ") : item.category_name;
        copy.append(node("p",label,"study-meta"),node("h2",saved ? item.prompt : item.title));
        controls.append(link("Open topic",path));
    } else copy.append(node("h2","Question no longer available"));
    if (saved) {
        const remove = button("Remove",async () => {
            remove.disabled = true;
            try {
                await update(item,"saved",false);
                const target = [...list.children].find(item=>item!==row&&!item.hidden);
                row.remove();
                if (!list.childElementCount && cursor === null) empty();
                else summary();
                (target?.querySelector("a,button") ?? list.querySelector("a") ?? more).focus();
            } catch (e) {
                status.textContent = errorText(e);
                remove.disabled = false;
            }
        });
        controls.append(remove);
    } else {
        const meter = node("progress");
        meter.max = item.published;
        meter.value = item.studied;
        meter.setAttribute("aria-label",item.title + " study progress");
        copy.append(node("p",item.studied + " of " + item.published + " studied"),meter);
    }
    return row;
}
async function load() {
    more.hidden = true;
    status.textContent = "Loading your workspace...";
    try {
        const result = await api(saved ? "/saved?after=" + cursor : "/progress");
        const rows = result.items.map(entry);
        list.append(...rows);
        const paging = cursor > 0;
        cursor = result.next_after ?? null;
        more.hidden = cursor === null;
        more.textContent = "Load more";
        if (!list.childElementCount) return empty();
        if (saved) summary();
        else {
            const total = result.items.reduce((n,i) => n+i.published,0);
            const done = result.items.reduce((n,i) => n+i.studied,0);
            status.textContent = done + " of " + total + " questions studied / " + Math.round(done/total*100) + "%";
        }
        if (paging) rows[0]?.querySelector("a,button")?.focus();
    } catch (e) {
        status.textContent = errorText(e);
        if (!signal.aborted && e.message === "401") { location.replace("/login"); return; }
        more.hidden = false;
        more.textContent = "Retry";
    }
}
more.addEventListener("click",load);
window.addEventListener("pageshow",e => { if (e.persisted) location.reload(); },{signal});
load();

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/personal.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
