(() => {
 "use strict";
 const get=id=>document.getElementById(id);
 const say=(el,text,error=false)=>{if(!el)return;el.textContent=text;el.dataset.error=String(error)};
 async function post(path,body){
   const r=await fetch("/api/v1/auth/"+path,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
   const result=await r.json().catch(()=>({}));
   if(!r.ok)throw Error(typeof result.detail==="string"?result.detail:"Could not save changes. Try again.");
   return result;
 }
 function start(signal){
  for(const time of document.querySelectorAll("time[data-account-time]")){const date=new Date(time.dateTime);if(!Number.isNaN(date.valueOf()))time.textContent=new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"}).format(date)}
  const profile=get("account-profile-form");
  if(profile)profile.addEventListener("submit",async event=>{
   event.preventDefault();const button=profile.querySelector('button[type=submit]'),status=get("profile-save-status");
   if(button.disabled)return;button.disabled=true;profile.setAttribute("aria-busy","true");say(status,"Saving profile...");
   try{
    const result=await post("profile",{name:get("profile-name").value,target_role_id:get("profile-role").value?Number(get("profile-role").value):null,level:get("profile-level").value||null});
    for(const el of document.querySelectorAll("[data-profile-name]"))el.textContent=result.name;
    for(const el of document.querySelectorAll("[data-profile-initials]"))el.textContent=result.name.trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]?.toUpperCase()||"").join("");
    get("profile-name").value=result.name;
    window.dispatchEvent(new Event("ic:account-profile-updated"));say(status,"Profile saved. Your next interview will use these preferences.");
   }catch(error){say(status,error.message,true)}
   finally{profile.removeAttribute("aria-busy");button.disabled=false}
  },{signal});
  const change=get("account-password-form"),visibility=get("account-password-visibility");
  if(change&&visibility)visibility.addEventListener("click",()=>{
    const show=visibility.getAttribute("aria-pressed")!=="true";visibility.setAttribute("aria-pressed",String(show));
    for(const id of ["current-password","new-password","confirm-password"])get(id).type=show?"text":"password";
    visibility.textContent=show?"Hide passwords":"Show passwords";
  },{signal});
  if(change)change.addEventListener("submit",async event=>{
   event.preventDefault();const button=change.querySelector('button[type=submit]'),status=get("password-save-status"),password=get("new-password").value;
   if(button.disabled)return;
   if(password!==get("confirm-password").value){say(status,"The new passwords do not match.",true);get("confirm-password").focus();return}
   button.disabled=true;change.setAttribute("aria-busy","true");say(status,"Changing password...");
   try{await post("change-password",{current_password:get("current-password").value,new_password:password});change.reset();say(status,"Password changed. Sign in again.");window.ICNotify?.next("success","Password updated","Sign in with your new password.");location.replace("/login")}
   catch(error){say(status,error.message,true);button.disabled=false;change.removeAttribute("aria-busy")}
  },{signal});
  const audio=get("account-audio-form");
  if(audio){
   const rates=["0.85","1","1.15","1.25"],voice=get("account-voice"),rate=get("account-rate");
   let prior={};try{prior=JSON.parse(sessionStorage.getItem("ic:guest-audio")||(window.ICCookieConsent?.allowsPreferences()?localStorage.getItem("ic:guest-audio"):null)||"{}")}catch{}
   rate.value=rates.includes(String(prior.rate))?String(prior.rate):"1";
   function refresh(){
     const chosen=voice.value||prior.voice||"";
     voice.replaceChildren(new Option("Browser default",""));
     for(const v of (window.speechSynthesis?.getVoices()||[]).filter(v=>v.localService&&/^en(?:-|$)/i.test(v.lang)))voice.append(new Option(v.name,v.voiceURI||v.name));
     if([...voice.options].some(o=>o.value===chosen))voice.value=chosen;
   }
   refresh();window.speechSynthesis?.addEventListener("voiceschanged",refresh,{signal});
   audio.addEventListener("submit",event=>{
     event.preventDefault();
     if(!rates.includes(rate.value))return;
     try{const value=JSON.stringify({voice:voice.value,rate:rate.value});sessionStorage.setItem("ic:guest-audio",value);if(window.ICCookieConsent?.allowsPreferences())localStorage.setItem("ic:guest-audio",value);say(get("audio-save-status"),"Voice preferences saved on this browser.")}
     catch{say(get("audio-save-status"),"Browser storage is unavailable. Choose your voice in Configure.",true)}
   },{signal});
  }
  const search=get("account-history-search");
  if(search){
    const role=get("account-history-role"),duration=get("account-history-duration"),rows=[...document.querySelectorAll("[data-history-row]")],message=get("account-history-results");
    const actions=document.createElement("div");actions.className="ic-account-filter-actions";
    const clear=document.createElement("button");clear.type="button";clear.className="ic-account-text-button";clear.textContent="Clear filters";
    message.before(actions);actions.append(message,clear);
    const filter=()=>{
      const query=search.value.trim().toLocaleLowerCase();let visible=0;
      rows.forEach(row=>{const match=(!query||row.textContent.toLocaleLowerCase().includes(query))&&(!role.value||row.dataset.historyRole===role.value)&&(!duration.value||row.dataset.historyDuration===duration.value);row.hidden=!match;visible+=Number(match)});
      say(message,visible+" of "+rows.length+" interviews");get("account-history-empty").hidden=visible!==0;clear.disabled=!search.value&&!role.value&&!duration.value;
    };
    search.addEventListener("input",filter,{signal});role.addEventListener("change",filter,{signal});duration.addEventListener("change",filter,{signal});clear.addEventListener("click",()=>{search.value="";role.value="";duration.value="";filter();search.focus()},{signal});filter();
  }
 }
 const registry=window.ICPageInitializers ||= new Map();registry.set("/v2-static/account-workspace.js",start);
 if(!document.currentScript?.dataset.icModule&&!document.documentElement.hasAttribute("data-ic-loading")){
   const scope=window.ICPageScope ||= new AbortController();start(scope.signal);
 }
})();
