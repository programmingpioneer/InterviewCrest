(()=>{"use strict";
const $=id=>document.getElementById(id),panel=$("public-sharing-panel");if(!panel)return;
const endpoint="/api/v1/auth/workspace-sharing",options=$("sharing-options"),manage=$("manage-sharing"),done=$("publish-profile"),copy=$("copy-public-url"),view=$("view-public-profile"),preview=$("private-preview-link"),list=$("sharing-session-list"),status=$("sharing-status"),privateBtn=$("visibility-private"),publicBtn=$("visibility-public");
let state=null,busy=false;
function visibility(){for(const [button,on] of [[privateBtn,state?.enabled===false],[publicBtn,state?.enabled===true]]){button.disabled=busy||!state;button.setAttribute("aria-pressed",String(on))}done.disabled=busy||!state;manage.disabled=busy||!state;copy.disabled=busy||!state?.enabled;}
function say(text,error=false){status.textContent=text;status.dataset.error=String(error)}
async function call(body){let r;try{r=await fetch(endpoint,{method:body?"POST":"GET",credentials:"same-origin",cache:"no-store",headers:body?{"Content-Type":"application/json"}:{},body:body?JSON.stringify(body):undefined})}catch{throw Error(window.ICErrors?.network("sharing")||"Connection unavailable. Check your connection and retry.")}const data=await r.json().catch(()=>null);if(!r.ok)throw Error(window.ICErrors?.http(r.status,data?.detail,"sharing")||"Sharing could not be updated. Check your selection and retry.");if(!data)throw Error("The sharing response was incomplete. Refresh to confirm your current privacy setting.");return data}
function selected(){return [...list.querySelectorAll("input:checked")].map(x=>x.value)}
function render(data){const previous=state;state=data;visibility();$("sharing-state").textContent=data.enabled?"Public profile":"Only you can see it";
for(const el of document.querySelectorAll("[data-sharing-label]"))el.textContent=data.enabled?"Public Profile":"Private Profile";
const url=data.handle?"/u/"+encodeURIComponent(data.handle):"";for(const el of document.querySelectorAll("[data-sharing-url]"))el.textContent=data.enabled?url:"Private";
view.hidden=!data.enabled;view.href=data.enabled?url:"#";copy.hidden=!data.enabled;preview.hidden=data.enabled;
if(data.handle&&previous&&!previous.handle){const input=$("pf-username"),badge=$("hero-username-badge");if(input)input.value=data.handle;if(badge)badge.textContent="@"+data.handle;}
list.replaceChildren();if(!data.sessions.length){const p=document.createElement("p");p.textContent="No completed interviews yet.";list.append(p)}
for(const row of data.sessions){const label=document.createElement("label");label.className="profile-share-session";const box=document.createElement("input");box.type="checkbox";box.value=row.id;box.checked=row.selected;const name=document.createElement("span");name.textContent=row.role+" - "+row.mode+" - "+row.date+" - "+(row.score===null?"Not assessed":row.score+" / 100");label.append(box,name);list.append(label)}
manage.textContent="Choose activities ("+selected().length+")";done.textContent=data.enabled?"Save activities":"Done";}
async function refresh(){if(busy)return;try{render(await call())}catch(e){state=null;visibility();say(e.message,true);view.hidden=true;copy.hidden=true}}
function showOptions(open){options.hidden=!open;manage.setAttribute("aria-expanded",String(open));if(open)done.textContent=state?.enabled?"Save activities":"Done";}
manage.addEventListener("click",()=>showOptions(options.hidden));list.addEventListener("change",()=>{manage.textContent="Choose activities ("+selected().length+")"});
async function save(enabled){if(busy||!state)return;const ids=enabled?selected():[];if(ids.length>30){say("Choose up to 30 activities.",true);return}busy=true;visibility();panel.setAttribute("aria-busy","true");say("Saving...");try{render(await call({enabled,session_ids:ids}));showOptions(false);say(enabled?"Public profile saved.":"Profile is private.")}catch(e){say(e.message,true)}finally{busy=false;visibility();panel.removeAttribute("aria-busy")}}
privateBtn.addEventListener("click",()=>{if(state?.enabled)save(false)});publicBtn.addEventListener("click",()=>{if(!state?.enabled)save(true)});done.addEventListener("click",()=>{if(state?.enabled)save(true);else showOptions(false)});
copy.addEventListener("click",async()=>{if(!state?.enabled||busy)return;try{await navigator.clipboard.writeText(location.origin+"/u/"+encodeURIComponent(state.handle));say("Public link copied.")}catch{say("Clipboard access is unavailable. Open View profile and copy the address.",true)}});
window.addEventListener("ic:account-profile-updated",refresh);refresh();
})();
