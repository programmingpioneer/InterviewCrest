(() => {
  "use strict";
  const root=document.getElementById("profile-workspace");if(!root)return;
  const $=id=>document.getElementById(id),say=(id,text,error=false)=>{const el=$(id);if(el){el.textContent=text;el.dataset.error=String(error)}};
  const api="/api/v1/auth/";
  async function request(path,method="GET",body,headers={}){
    const sent=body!==undefined;
    let response;
    try{response=await fetch(api+path,{method,credentials:"same-origin",cache:"no-store",headers:sent?{"Content-Type":"application/json",...headers}:headers,body:sent?(body instanceof Blob?body:JSON.stringify(body)):undefined});}
    catch{throw Error(window.ICErrors?.network("profile")||"Connection unavailable. Check your connection and retry.");}
    const result=await response.json().catch(()=>null);
    if(!response.ok)throw Error(window.ICErrors?.http(response.status,result?.detail,"profile")||"Unable to save. Check the fields and try again.");
    if(!result)throw Error("The response was incomplete. Refresh to check whether your changes were saved.");
    return result;
  }
  const modeButtons=[...root.querySelectorAll("[data-mode-duration]")];
  let duration=Number(modeButtons.find(b=>b.getAttribute("aria-pressed")==="true")?.dataset.modeDuration||900);
  function selectDuration(value){duration=Number(value);modeButtons.forEach(b=>b.setAttribute("aria-pressed",String(Number(b.dataset.modeDuration)===duration)))}
  let changingMode=false,saving=false;
  modeButtons.forEach(button=>button.addEventListener("click",async()=>{
    if(changingMode||saving)return;
    changingMode=true;modeButtons.forEach(b=>b.disabled=true);say("duration-save-status","Saving default format...");
    try{const result=await request("workspace-duration","POST",{duration:Number(button.dataset.modeDuration)});selectDuration(result.duration);say("duration-save-status","Default format saved. It will be selected in your next Configure page.")}
    catch(error){say("duration-save-status",error.message,true)}
    finally{changingMode=false;modeButtons.forEach(b=>b.disabled=false)}
  }));
  const input=id=>$(id).value.trim();
  function initials(name){return name.trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]?.toUpperCase()||"").join("")||"IC"}
  function avatar(has,name){
    for(const slot of root.querySelectorAll("[data-avatar-slot]")){
      const span=document.createElement("span");span.dataset.profileInitials="";span.textContent=initials(name);
      slot.dataset.privateAvatarPresent=String(has);delete slot.dataset.privateAvatarReady;
      slot.replaceChildren(span);
    }
    $("remove-avatar").hidden=!has;
  }
  const form=$("account-profile-form");
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(saving||changingMode)return;
    const btn=form.querySelector('button[type=submit]');saving=true;btn.disabled=true;form.setAttribute("aria-busy","true");$("profile-saved-badge").hidden=true;say("profile-save-status","Saving your profile...");
    try{
      const result=await request("workspace-profile","POST",{name:input("pf-name"),handle:input("pf-username"),headline:input("pf-headline"),location:input("pf-location"),bio:input("pf-bio"),linkedin:input("pf-linkedin"),github:input("pf-github"),portfolio:input("pf-portfolio"),twitter:input("pf-x"),target_role_id:input("pf-role")?Number(input("pf-role")):null,level:input("pf-level")||null,domains:input("pf-domains"),weekly_goal:Number(input("pf-cadence")),prep_focus:input("pf-focus"),duration});
      $("pf-name").value=result.name;$("pf-username").value=result.handle;$("pf-x").value=result.twitter;
      $("hero-display-name").textContent=result.name;$("hero-username-badge").textContent=result.handle?"@"+result.handle:"No handle yet";
      const role=$("pf-role"),level=$("pf-level");$("profile-role-display").textContent=role.options[role.selectedIndex].textContent+" · "+level.options[level.selectedIndex].textContent;
      $("profile-goal-display").textContent=result.weekly_goal?result.weekly_goal+" sessions / week":"Not set";
      avatar(result.has_avatar,result.name);selectDuration(result.duration);
      $("profile-saved-badge").hidden=false;say("profile-save-status","Saved. Your sharing settings are unchanged.");window.dispatchEvent(new Event("ic:account-profile-updated"));
    }catch(error){say("profile-save-status",error.message,true)}
    finally{saving=false;btn.disabled=false;form.removeAttribute("aria-busy")}
  });
  let mediaBusy=false;
  function disableMedia(value){for(const b of root.querySelectorAll("[data-upload-kind],[data-remove-kind]"))b.disabled=value}
  modeButtons.forEach(b=>b.disabled=false);
  for(const b of root.querySelectorAll("[data-upload-kind]"))b.addEventListener("click",()=>{if(!mediaBusy)$("profile-image-"+b.dataset.uploadKind).click()});
  for(const kind of ["avatar","cover"]){
    const fileInput=$("profile-image-"+kind);
    fileInput.addEventListener("change",async()=>{
      const file=fileInput.files[0];fileInput.value="";if(!file||mediaBusy)return;
      if(file.size>4*1024*1024||!["image/jpeg","image/png","image/webp"].includes(file.type)){say("profile-media-status","Choose a JPG, PNG or WebP up to 4 MB.",true);return}
      mediaBusy=true;disableMedia(true);say("profile-media-status","Uploading and validating image...");
      try{
        await request("workspace-image/"+kind,"POST",file,{"Content-Type":file.type});
        if(kind==="avatar")avatar(true,$("hero-display-name").textContent);
        else{$("profile-cover-preview").src=api+"workspace-image/cover?v="+Date.now();$("remove-cover").hidden=false}
        say("profile-media-status","Image saved.");window.dispatchEvent(new Event("ic:account-profile-updated"));
      }catch(error){say("profile-media-status",error.message,true)}
      finally{mediaBusy=false;disableMedia(false)}
    });
    $("remove-"+kind).addEventListener("click",async()=>{
      if(mediaBusy)return;mediaBusy=true;disableMedia(true);
      try{await request("workspace-image/"+kind,"DELETE");if(kind==="avatar")avatar(false,$("hero-display-name").textContent);
        else{$("profile-cover-preview").src="/v2-static/profile-stitch-cover.webp";$("remove-cover").hidden=true}
        say("profile-media-status","Image removed.");window.dispatchEvent(new Event("ic:account-profile-updated"));
      }catch(error){say("profile-media-status",error.message,true)}
      finally{mediaBusy=false;disableMedia(false)}
    });
  }
  const pw=$("account-password-form"),visibility=$("profile-password-visibility");
  visibility?.addEventListener("click",()=>{const showing=visibility.getAttribute("aria-pressed")!=="true";visibility.setAttribute("aria-pressed",String(showing));visibility.textContent=showing?"Hide passwords":"Show passwords";for(const id of ["current-password","new-password","confirm-password"])$(id).type=showing?"text":"password"});
  pw.addEventListener("submit",async e=>{
    e.preventDefault();const btn=pw.querySelector('button[type=submit]');if(btn.disabled)return;
    const next=$("new-password").value;
    if(next!==$("confirm-password").value){say("password-save-status","The new passwords do not match. Enter the same new password in both fields.",true);$("confirm-password").focus();return}
    btn.disabled=true;say("password-save-status","Updating password...");
    try{await request("change-password","POST",{current_password:$("current-password").value,new_password:next});pw.reset();say("password-save-status","Password updated. Sign in again.");window.ICNotify?.next("success","Password updated","Sign in with your new password.");location.replace("/login")}
    catch(error){say("password-save-status",error.message,true);btn.disabled=false}
  });
  let sessionBusy=false;
  function renderSessions(list){
    const nodes=list.map(s=>{
      const row=document.createElement("article");row.className="profile-session-row";row.dataset.sessionRow=s.id;
      const icon=document.createElement("span");icon.className="profile-session-icon";icon.textContent="•";
      const info=document.createElement("div"),title=document.createElement("strong"),date=document.createElement("span");
      title.textContent=s.current?"Current browser session":"Other signed-in session";
      const expiry=new Date(s.expires_at);date.textContent="Expires "+new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"}).format(expiry);
      info.append(title,date);
      const act=document.createElement(s.current?"span":"button");act.className=s.current?"profile-state teal":"profile-secondary";act.textContent=s.current?"Current":"Revoke";if(!s.current){act.type="button";act.dataset.revokeSession=s.id}
      row.append(icon,info,act);return row;
    });
    $("workspace-sessions").replaceChildren(...nodes);$("active-sessions-count").textContent=list.length+" Active";$("signout-all-btn").disabled=list.length<=1;
  }
  async function revoke(id){
    if(sessionBusy)return;
    sessionBusy=true;const button=$("signout-all-btn"),prev=button.disabled;button.disabled=true;
    $("workspace-sessions").setAttribute("aria-busy","true");say("session-status","Updating active sessions...");
    try{const result=await request("workspace-sessions/"+(id?"revoke":"revoke-others"),"POST",id?{session_id:id}:{});renderSessions(result.sessions);say("session-status",id?"Session revoked.":"All other sessions revoked.")}
    catch(error){button.disabled=prev;say("session-status",error.message,true)}
    finally{sessionBusy=false;$("workspace-sessions").removeAttribute("aria-busy")}
  }
  $("workspace-sessions").addEventListener("click",e=>{const btn=e.target.closest("[data-revoke-session]");if(btn){btn.disabled=true;revoke(Number(btn.dataset.revokeSession)).finally(()=>btn.disabled=false)}});
  $("signout-all-btn").addEventListener("click",()=>{if(confirm("Sign out all other sessions? This browser stays signed in."))revoke(null)});
  $("profile-signout").addEventListener("click",async()=>{const btn=$("profile-signout");btn.disabled=true;try{await request("logout","POST");window.ICNotify?.next("success","Signed out","Your saved interviews remain in your account.");window.ICAuthStateChanged?.();location.replace("/login")}catch(error){btn.disabled=false;say("session-status",error.message,true)}});
  const audio=$("account-audio-form"),voice=$("account-voice"),rate=$("account-rate");
  let prior={};try{prior=JSON.parse(sessionStorage.getItem("ic:guest-audio")||(window.ICCookieConsent?.allowsPreferences()?localStorage.getItem("ic:guest-audio"):null)||"{}")}catch{}
  const rates=["0.85","1","1.15","1.25"];rate.value=rates.includes(String(prior.rate))?String(prior.rate):"1";
  function voices(){const selected=voice.value||prior.voice||"";voice.replaceChildren(new Option("Browser default",""));for(const v of (window.speechSynthesis?.getVoices()||[]).filter(v=>v.localService&&/^en(?:-|$)/i.test(v.lang)))voice.append(new Option(v.name,v.voiceURI||v.name));if([...voice.options].some(o=>o.value===selected))voice.value=selected}
  voices();window.speechSynthesis?.addEventListener("voiceschanged",voices);
  audio.addEventListener("submit",e=>{e.preventDefault();try{const value=JSON.stringify({voice:voice.value,rate:rate.value});sessionStorage.setItem("ic:guest-audio",value);if(window.ICCookieConsent?.allowsPreferences())localStorage.setItem("ic:guest-audio",value);say("audio-save-status","Saved on this browser.")}catch{say("audio-save-status","Browser storage is unavailable. Choose your voice in Configure.",true)}});
  for(const a of document.querySelectorAll(".ic-archive-shell-nav a")){if(a.getAttribute("href")==="/profile")a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")}
})();
