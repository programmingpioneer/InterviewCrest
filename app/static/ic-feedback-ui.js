/* Safe, actionable error copy for same-origin API and device failures.
   Never echo arbitrary response details, request values or browser diagnostics. */
(() => {
 "use strict";
 if(window.ICErrors)return;
 const actions={login:"signing in",register:"creating your account",verify:"verifying your email",forgot:"requesting a reset link",reset:"resetting your password",profile:"saving changes",sharing:"updating sharing",deletion:"confirming your request",interview:"continuing your interview",report:"opening your report"};
 const what=scope=>actions[scope]||"continuing";
 const network=(scope,online=navigator.onLine)=>online===false?"You're offline. Check your internet connection, then retry.":"Could not reach InterviewCrest while "+what(scope)+". Check your connection, then verify the current status before retrying.";
 const common={
  403:"Access is not permitted. Sign in with the correct account or reopen this page and retry.",
  408:"The request timed out. Check your connection and retry.",
  413:"The upload is too large. Choose a JPG, PNG or WebP image under 4 MB.",
  429:"Too many attempts. Wait a few minutes before trying again.",
  500:"InterviewCrest is temporarily unavailable. Wait a moment and try again."
 };
 // Only exact known server messages may select a more precise instruction.
 const known=new Map([
  ["Practice session unavailable. Unclaimed sessions expire after 24 hours.","This practice session is unavailable. Unclaimed sessions expire after 24 hours. Open Configure to start a new interview."],
  ["The session changed. Refresh to load your saved answer.","Your interview changed in another request. Refresh to load the latest saved answer before retrying."],
  ["The session changed. Refresh to load your report.","Your report changed in another request. Refresh to load the latest saved report."],
  ["This interview cannot be discarded.","This interview is no longer empty. Reopen your report or refresh the current session."],
  ["Open setup first to initialize your private practice session.","Your private session is not ready. Reopen Configure, complete the device checks and try again."],
  ["Focus selection is inconsistent.","The interview focus is not valid. Select one focus again in Configure."],
  ["Setup changed. Start a fresh practice session.","Your setup has changed. Return to Configure and start a new interview."],
  ["Choose a supported role and interview focus.","Choose a supported job title and one interview focus in Configure."],
  ["Practice limit reached. Try again later.","Your practice limit has been reached. Wait before starting another interview."],
  ["This question is not available.","This question is no longer available. Refresh to load the current question."],
  ["Answer waiting time has expired.","The time to begin answering has expired. Continue to the next available question."],
  ["The answer timer has not expired.","Your answer time is still running. Wait or submit your captured answer."],
  ["This turn is not available. Load the current question.","This turn is no longer available. Refresh to load the current question."],
  ["Start the voice call first.","The call has not started. Select Start Call first."],
  ["Only captured spoken answers are accepted in this timed interview.","This interview accepts voice answers only. Retry the microphone and speak before submitting."],
  ["Answer time has expired.","Your answer time has expired. Continue to the next available question."],
  ["Sign in to attach the report to your account.","Sign in to save this report to your account, then return to the report."],
  ["Finish the interview before saving the report.","Finish the interview before saving the report."],
  ["Choose a supported target role","That role is not supported. Choose a role from the available list."],
  ["Make your profile private before changing its public handle.","Your profile is public. Make it private before changing its username."],
  ["That handle is already reserved.","That username is unavailable. Choose a different username."],
  ["Account changed. Sign in again.","Your account changed. Sign in again and retry."],
  ["Account changed; sign in again","Your account changed. Sign in again and retry."],
  ["Choose a JPG, PNG or WebP up to 4 MB.","The image is missing or too large. Choose a JPG, PNG or WebP up to 4 MB."],
  ["Invalid or unsupported image. Choose a JPG, PNG or WebP up to 4 MB.","The image could not be read. Choose a valid JPG, PNG or WebP up to 4 MB."],
  ["Only JPG, PNG or WebP images are accepted.","That image format is not supported. Choose JPG, PNG or WebP."],
  ["Image storage is temporarily unavailable.","Image storage is temporarily unavailable. Wait a moment and try again."],
  ["Session unavailable.","That signed-in session is no longer available. Refresh your session list."],
  ["Use Sign Out for your current session.","That is your current session. Use Sign Out instead."],
  ["Wait 60 seconds before requesting another code","A verification code was recently requested. Wait 60 seconds before requesting another."],
  ["Email verification is not configured for this account","Email verification is temporarily unavailable. Try again later or contact support."],
  ["Invalid or expired verification code","Your verification code is invalid or expired. Check the latest email or request a new code."]
 ]);
 const protectedAuth=new Set(["login","register","verify","forgot","reset"]);
 const http=(status,detail,scope="profile")=>{
  if(!protectedAuth.has(scope)&&typeof detail==="string"&&known.has(detail)&&status>=400&&status<600)return known.get(detail);
  if(status>=500)return common[500];
  if(status===413)return scope==="profile"?common[413]:"The request is too large. Shorten the input and retry.";
  if(status===429||status===408)return common[status];
  if(scope==="login"&&[400,401,403,404,422].includes(status))return "Sign-in could not be completed. Check your email and password, verify your email if needed, or reset your password.";
  if(scope==="register")return "Registration could not be completed. Check your account details and password requirements, then retry.";
  if(scope==="verify")return "Verification could not complete. Check your latest six-digit code or request a new code.";
  if(scope==="forgot")return "The reset request could not be completed. Check the email address and try again.";
  if(scope==="reset")return "The password could not be reset. Request a new reset link, then choose a password that meets the requirements.";
  if(status===401)return "Your session is no longer signed in. Sign in again, then retry.";
  if(status===403)return common[403];
  if(status===404)return scope==="interview"?"This interview is unavailable. Reopen Configure or return to your saved History.":"The requested item is unavailable. Reopen the page and try again.";
  if(status===409)return "The information changed while you were working. Refresh to check the latest state before trying again.";
  if(status===400||status===422)return scope==="interview"?"Your interview request was not valid. Check the current question or Configure choices, then retry.":"Check the indicated fields and correct any invalid values, then try again.";
  return "Unable to complete the action. Check your connection and retry.";
 };
 const media=(device,reason)=>{
  const d=device==="camera"?"camera":"microphone",name=d[0].toUpperCase()+d.slice(1);
  if(reason==="NotAllowedError"||reason==="SecurityError")return name+" permission denied. Allow access in browser site settings, then retry.";
  if(reason==="NotFoundError"||reason==="DevicesNotFoundError")return "No "+d+" detected. Connect a "+d+" and retry.";
  if(reason==="NotReadableError"||reason==="AbortError")return name+" could not start. Close other "+(d==="camera"?"camera":"audio")+" apps, check the device connection and retry.";
  if(reason==="TimeoutError")return name+" setup timed out. Check the permission prompt and retry.";
  if(reason==="NotSupportedError")return name+" access is unavailable here. Open InterviewCrest in a supported browser over a secure connection, then retry.";
  return name+" could not start. Check device connection and browser permissions, then retry.";
 };
 window.ICErrors=Object.freeze({http,network,media});
})();
(() => {
 "use strict";
 if(window.ICNotify)return;
 const key="ic:next-notice",recent=new Map(),seen=new WeakMap();
 let host=null;
 const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;};
 function clean(value){return String(value||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"your email").replace(/\b[0-9a-f]{32,}\b/gi,"[reference]").slice(0,220).trim();}
 function container(){
  const parent=document.querySelector("dialog[open]")||document.body;
  if(!host){host=make("div","ic-toast-region");host.setAttribute("role","region");host.setAttribute("aria-label","Notifications");}
  if(host.parentElement!==parent)parent.append(host);
  const rect=document.querySelector("header")?.getBoundingClientRect();
  host.style.setProperty("--ic-toast-top",Math.max(12,Math.min((rect?.bottom||0)+10,144))+"px");
  return host;
 }
 function show(kind,title,message,{announce=true}={}){
  if(!["success","error","info"].includes(kind))return;
  title=clean(title);message=clean(message);
  if(!message)return;
  const id=kind+"|"+title+"|"+message,now=Date.now();
  if(now-(recent.get(id)||0)<2500)return;recent.set(id,now);
  if(recent.size>64)for(const [k,t] of recent)if(now-t>6000)recent.delete(k);
  const root=container(),item=make("div","ic-toast ic-toast-"+kind);
  if(announce)item.setAttribute("role",kind==="error"?"alert":"status");
  const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),path=document.createElementNS(ns,"path");
  svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.setAttribute("class","ic-toast-icon");path.setAttribute("fill","none");path.setAttribute("stroke","currentColor");path.setAttribute("stroke-width","2");path.setAttribute("stroke-linecap","round");path.setAttribute("stroke-linejoin","round");
  path.setAttribute("d",kind==="success"?"M20 6 9 17l-5-5":kind==="error"?"M12 8v5m0 3h.01M12 3 2.8 20h18.4L12 3z":"M12 11v5m0-8h.01M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z");svg.append(path);
  const body=make("div","ic-toast-copy");body.append(make("strong","",title||"Update"),make("p","",message));
  const dismiss=make("button","ic-toast-dismiss");dismiss.type="button";dismiss.setAttribute("aria-label","Dismiss notification");const closeSvg=document.createElementNS(ns,"svg"),closePath=document.createElementNS(ns,"path");closeSvg.setAttribute("viewBox","0 0 24 24");closeSvg.setAttribute("aria-hidden","true");closePath.setAttribute("d","M6 6l12 12M18 6L6 18");closePath.setAttribute("fill","none");closePath.setAttribute("stroke","currentColor");closePath.setAttribute("stroke-width","2");closePath.setAttribute("stroke-linecap","round");closeSvg.append(closePath);dismiss.append(closeSvg);
  let timer;const close=()=>{clearTimeout(timer);item.remove()};const expire=()=>{clearTimeout(timer);timer=setTimeout(close,kind==="error"?6800:4200);};
  dismiss.addEventListener("click",close);item.addEventListener("mouseenter",()=>clearTimeout(timer));item.addEventListener("mouseleave",expire);
  item.addEventListener("focusin",()=>clearTimeout(timer));item.addEventListener("focusout",expire);
  item.append(svg,body,dismiss);item.icDismiss=close;root.prepend(item);const limit=matchMedia("(max-width:550px)").matches?1:3;while(root.children.length>limit){const previous=root.lastElementChild;if(previous.icDismiss)previous.icDismiss();else previous.remove()}expire();return close;
 }
 window.ICNotify={show,success:(t,m)=>show("success",t,m),error:(t,m)=>show("error",t,m),info:(t,m)=>show("info",t,m),next:(kind,title,message)=>{try{sessionStorage.setItem(key,JSON.stringify({kind,title:clean(title),message:clean(message),until:Date.now()+20000}));}catch{}}};
 const statusIds=[
 "login-status","register-status","verify-status","recovery-status","profile-save-status","profile-media-status","duration-save-status","sharing-status","audio-save-status","password-save-status","session-status","helpful-status","contact-success-text","contact-error","share-status","guest-message","device-status","camera-status","speaker-result"
 ];
 const localStatus=()=>[...statusIds.map(id=>document.getElementById(id)).filter(Boolean),...document.querySelectorAll(".ic-account-menu-status")];
 const errorWords=/failed|unable|unavailable|not supported|not found|could not|denied|blocked|invalid|expired|too many|try again|retry|does not match|do not match|not detected|disconnected|timed out|allow access|cannot|reconnect/i;
 const progressWords=/^(saving|uploading|validating|requesting|checking|preparing|updating|changing|signing|verifying|playing|please wait|loading|syncing)/i;
 function outcome(el,t){
  const id=el.id;
  if(id==="camera-status"&&document.querySelector(".call-stage[data-closing=true]"))return null;
  if(progressWords.test(t)||!t)return null;
  if(el.dataset.error==="true"||el.dataset.state==="error")return ["error","Action unsuccessful",t];
  if(id==="contact-success-text"&&/^Request saved/i.test(t))return ["success","Support request saved","Your request was saved. Email delivery is currently unavailable."];
  if(id==="contact-error")return ["error","Action unsuccessful",t];
  if(id==="recovery-status"&&/^(If eligible|If an account exists)/i.test(t))return ["info","Reset request processed",t];
  if(id==="helpful-status"){
   if(/marked helpful|reaction removed/i.test(t))return ["success","Article reaction saved",t];
   if(/sign in/i.test(t))return ["info","Sign in required",t];
   if(errorWords.test(t))return ["error","Reaction unavailable",t];
   return null;
  }
  if(id==="share-status"&&/copied/i.test(t))return ["success","Link copied","Your public profile link is ready to share."];
  if(id==="device-status"&&/^Microphone tested\./i.test(t))return null;
   if(id==="device-status"&&/^(Local microphone level only|Microphone connected)/i.test(t))return ["success","Microphone connected","Check the live level while you speak."];
  if(id==="camera-status"&&/^Camera (active|ready|test passed)/i.test(t)&&location.pathname==="/guest/setup")return ["success","Camera connected","Your camera preview is active."];
  if(id==="speaker-result"&&/^(Sample finished|Test tone finished|Playback test completed)/i.test(t))return ["info","Speaker test finished","If you did not hear it, check your volume."];
  if(["profile-save-status","profile-media-status","duration-save-status","sharing-status","audio-save-status","password-save-status","session-status"].includes(id)&&/^(saved|profile saved|image saved|image removed|default format saved|public profile saved|profile is private|public link copied|voice preferences saved|password updated|password changed|session revoked|all other sessions revoked)/i.test(t))return ["success","Changes saved",t];
  if(id==="guest-message"&&!/^Time is up|^No spoken answer|^Waiting|^Answer saved/i.test(t))return ["error","Check your interview",t];
  if(errorWords.test(t))return ["error","Action unsuccessful",t];
  if(["login-status","register-status"].includes(id)&&/check your account details/i.test(t))return ["error","Check your details",t];
  return null;
 }
 function snapshot(el){return [el.textContent.trim(),el.dataset.error||"",el.dataset.state||"",el.hidden].join("|");}
 let roomCameraWarning=null;
 function scan(){
  for(const el of localStatus()){
   const val=snapshot(el),before=seen.get(el);seen.set(el,val);if(before===undefined||before===val||el.hidden||el.closest("[hidden]"))continue;
   const roomCamera=el.id==="camera-status"&&location.pathname.startsWith("/guest/studio/");
   if(roomCamera&&/^Camera active/i.test(el.textContent.trim())){roomCameraWarning?.();roomCameraWarning=null;}
   const result=outcome(el,el.textContent.trim());if(result){const close=show(...result,{announce:!(el.hasAttribute("aria-live")||["status","alert"].includes(el.getAttribute("role")))});if(roomCamera&&result[0]==="error"&&close){roomCameraWarning?.();roomCameraWarning=close;}}
  }
 }
 // Only observe known action result elements; ignore changing transcripts,
 // timers, report review progress, score data, search counts and decorative status labels.
 localStatus().forEach(el=>seen.set(el,snapshot(el)));
 let queued=false;
 new MutationObserver(()=>{if(!queued){queued=true;requestAnimationFrame(()=>{queued=false;scan()});}}).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:["data-error","data-state","hidden"]});
 try{const pending=JSON.parse(sessionStorage.getItem(key)||"null");sessionStorage.removeItem(key);if(pending&&pending.until>Date.now())requestAnimationFrame(()=>show(pending.kind,pending.title,pending.message));}catch{}
 // Real pending work only. Keep destination skeletons, and show the selected
 // action's progress plus a compact branded status during longer work.
 const progress=make("div","ic-global-progress");progress.hidden=true;progress.setAttribute("role","progressbar");progress.setAttribute("aria-label","Working");progress.append(make("span",""));document.body.append(progress);
 const indicator=make("div","ic-async-indicator"),brand=make("span","ic-async-brand"),logo=make("img",""),caption=make("span","ic-async-copy");
 logo.src="/v2-static/favicon.svg";logo.alt="";logo.width=26;logo.height=26;brand.append(logo);indicator.append(brand,caption);indicator.hidden=true;indicator.setAttribute("role","status");indicator.setAttribute("aria-live","polite");indicator.setAttribute("aria-atomic","true");document.body.append(indicator);
 const submitters=new WeakMap(),marked=new Set();let progressTimer=null,indicatorTimer=null,progressFrame=null;
 document.addEventListener("submit",event=>{if(event.submitter)submitters.set(event.target,event.submitter);},true);
 const formLabels={"connected-register":"Creating your account...","connected-login":"Signing in...","connected-verify":"Verifying your email...","guest-setup":"Preparing your interview...","connected-forgot":"Requesting password reset...","connected-reset":"Updating your password..."};
 const buttonLabels={"otp-resend":"Checking verification delivery...","camera-toggle":"Connecting camera...","mic-toggle":"Connecting microphone...","check-speaker":"Preparing speaker test...","btn-preview-voice":"Preparing voice preview...","contact-send":"Sending your request..."};
 const work=()=>{
  const html=document.documentElement,room=document.querySelector(".call-stage"),forms=[...document.querySelectorAll('form[aria-busy="true"]:not([data-ic-content-skeleton])')];
  const buttons=new Set(document.querySelectorAll('button[aria-busy="true"]'));
  for(const form of forms){const selected=submitters.get(form);if(selected?.isConnected)buttons.add(selected);else{for(const b of form.elements){if(b.tagName==="BUTTON"&&b.type==="submit"&&b.disabled)buttons.add(b);}}}
  if(room?.dataset.saving==="true"||room?.dataset.callStarting==="true"||room?.dataset.recovering==="true"){
   const b=document.getElementById(room.dataset.callStarting==="true"?"call-start":room.dataset.recovering==="true"?"ic-session-retry":"send-turn");if(b&&!b.hidden)buttons.add(b);
   return {label:room.dataset.callStarting==="true"?"Connecting interview...":room.dataset.recovering==="true"?"Reconnecting...":"Saving your answer...",kind:"room",center:false,buttons};
  }
  if(html.hasAttribute("data-ic-loading")||html.dataset.icRoutePending==="true")return {label:"Opening page...",kind:"route",center:!room,buttons};
  const form=forms[0],button=[...buttons].find(b=>b.isConnected&&!b.hidden),panel=document.querySelector('#guest-score[aria-busy="true"],#public-sharing-panel[aria-busy="true"],#workspace-sessions[aria-busy="true"],.ic-deletion-page[aria-busy="true"]');
  if(!form&&!button&&!panel)return null;
  if(panel?.id==="guest-score"){const claim=document.getElementById("guest-claim");if(claim)buttons.add(claim);}
  const localPlan=!!document.querySelector('#interview-preparation:not([hidden])');
  return {label:formLabels[form?.id]||buttonLabels[button?.id]||(panel?.id==="guest-score"?"Opening full report...":"Processing your request..."),kind:"action",center:!room&&!localPlan,buttons};
 };
 function setHidden(node,hidden){if(node.hidden!==hidden)node.hidden=hidden;}
 function reconcileButtons(next){for(const b of marked)if(!next.has(b)){b.removeAttribute("data-ic-action-busy");marked.delete(b);}for(const b of next)if(b.isConnected&&!marked.has(b)){b.dataset.icActionBusy="true";marked.add(b);}}
 function clearProgress(){clearTimeout(progressTimer);clearTimeout(indicatorTimer);progressTimer=indicatorTimer=null;setHidden(progress,true);setHidden(indicator,true);reconcileButtons(new Set());}
 function updateProgress(){
  progressFrame=null;const active=work();
  if(!active){clearProgress();return;}
  if(!progress.isConnected)document.body.append(progress);if(!indicator.isConnected)document.body.append(indicator);
  reconcileButtons(active.buttons);
  if(progress.getAttribute("aria-label")!==active.label)progress.setAttribute("aria-label",active.label);
  if(caption.textContent!==active.label)caption.textContent=active.label;
  if(indicator.dataset.kind!==active.kind)indicator.dataset.kind=active.kind;
  if(progress.hidden&&!progressTimer)progressTimer=setTimeout(()=>{progressTimer=null;if(work())setHidden(progress,false);},140);
  if(!active.center){clearTimeout(indicatorTimer);indicatorTimer=null;setHidden(indicator,true);return;}
  if(indicator.hidden&&!indicatorTimer)indicatorTimer=setTimeout(()=>{indicatorTimer=null;if(work()?.center)setHidden(indicator,false);},300);
 }
 // Never turn an instant click into fake work. Reconcile aborted requests,
 // detached busy controls, and back/forward cache restores without a minimum delay.
 function queueProgress(){if(progressFrame===null)progressFrame=requestAnimationFrame(updateProgress);}
 new MutationObserver(queueProgress).observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:["aria-busy","data-ic-route-pending","data-ic-loading","data-saving","data-call-starting","data-recovering","disabled","hidden"]});
 updateProgress();
 addEventListener("pagehide",()=>{if(progressFrame!==null)cancelAnimationFrame(progressFrame);progressFrame=null;clearProgress();});
 addEventListener("pageshow",e=>{if(e.persisted){host?.remove();host=null;localStatus().forEach(el=>seen.set(el,snapshot(el)));updateProgress();}});
})();


/* Connection state and first-party storage preferences. No analytics or tracking. */
(() => {
 "use strict";
 if(window.ICSiteStatus)return;
 const consentKey="ic:cookie-consent:v1", ttl=180*24*60*60*1000;
 const make=(tag,cls,text)=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;};
 const btn=(label,cls)=>{const el=make("button",cls,label);el.type="button";return el;};
 const nav=()=>document.querySelector("[data-shared-navbar]")||document.querySelector("header");
 const live=()=>/^\/(?:guest\/studio\/|interview\/room\/|role-interview\/room\/|topic-interview\/room\/)/.test(location.pathname)||!!document.querySelector(".call-stage[data-call-state=active]");
 let choice=null,cookie=null,cookieObserver=null,network=null,networkTimer=null,retryTimer=null,inflight=null,epoch=0,attempts=0,state="idle";
 function readChoice(){
  if(choice)return choice;
  try{
   const r=JSON.parse(localStorage.getItem(consentKey)||sessionStorage.getItem(consentKey)||"null");
   if(r?.version===1&&["essential","preferences"].includes(r.choice)&&Number.isFinite(r.expires)&&r.expires>Date.now())choice=r.choice;
  }catch{}
  return choice;
 }
 function allowsPreferences(){return readChoice()==="preferences";}
 function updateCookieGeometry(){
  if(!cookie||cookie.hidden)return;
  const mobile=document.querySelector(".ic-mobile-bottom"),r=mobile?.getBoundingClientRect();
  const floor=r&&getComputedStyle(mobile).display!=="none"?Math.max(0,r.height):0;
  cookie.style.setProperty("--ic-cookie-floor",floor+"px");
  document.body.style.setProperty("--ic-cookie-reserve",Math.ceil(cookie.getBoundingClientRect().height+16)+"px");
 }
 function dismissCookie(){
  if(!cookie)return;
  cookie.hidden=true;document.body.removeAttribute("data-ic-cookie-open");
  document.body.style.removeProperty("--ic-cookie-reserve");
 }
 function choose(value){
  choice=value;
  const record=JSON.stringify({version:1,choice:value,expires:Date.now()+ttl});
  try{localStorage.setItem(consentKey,record);}catch{try{sessionStorage.setItem(consentKey,record)}catch{}}
  if(value==="essential"){
   try{for(const k of ["ic:guest-audio","ic-nav-compact"])localStorage.removeItem(k)}catch{}
  }
  dismissCookie();window.dispatchEvent(new CustomEvent("ic:cookie-consent",{detail:{choice:value}}));
 }
 function openCookie({force=false,focus=false}={}){
  if(!document.body||live()||(!force&&readChoice()))return;
  if(!cookie){
   cookie=make("section","ic-cookie-banner");cookie.id="ic-cookie-banner";cookie.setAttribute("aria-labelledby","ic-cookie-heading");cookie.hidden=true;
   const intro=make("div","ic-cookie-intro"),heading=make("h2","","Your cookie preferences");heading.id="ic-cookie-heading";
   const copy=make("p","","Essential cookies keep sign-in and interviews working. Optional preferences remember your voice and interface choices. No advertising trackers are used.");
   const policy=make("a","ic-cookie-policy","Cookie policy");policy.href="/cookies#cookies";
   intro.append(heading,copy,policy);
   const actions=make("div","ic-cookie-actions"),essential=btn("Essential only","ic-cookie-button secondary"),allow=btn("Allow preferences","ic-cookie-button primary");
   essential.addEventListener("click",()=>choose("essential"));allow.addEventListener("click",()=>choose("preferences"));actions.append(essential,allow);
   cookie.append(intro,actions);document.body.append(cookie);
   if(typeof ResizeObserver!=="undefined"){cookieObserver=new ResizeObserver(updateCookieGeometry);cookieObserver.observe(cookie);}
  }
  cookie.hidden=false;document.body.dataset.icCookieOpen="true";updateCookieGeometry();
  if(focus)cookie.querySelector("button")?.focus();
 }
 function mountNetwork(){
  if(!network){
   network=make("section","ic-network-banner");network.id="ic-network-banner";network.hidden=true;
   const text=make("div","ic-network-copy"),heading=make("strong"),desc=make("span");
   heading.id="ic-network-title";desc.id="ic-network-text";text.setAttribute("role","status");text.setAttribute("aria-live","polite");text.append(heading,desc);
   const controls=make("div","ic-network-controls"),retry=btn("Retry connection","ic-network-retry"),help=make("a","ic-network-help","Connection help");
   retry.addEventListener("click",()=>check(true));help.href="/help#network-help";controls.append(retry,help);network.append(text,controls);
  }
  const header=nav();
  if(header){
   if(header.nextElementSibling!==network)header.insertAdjacentElement("afterend",network);
   network.style.setProperty("--ic-network-top",getComputedStyle(header).position==="sticky"?header.getBoundingClientRect().height+"px":"0px");
  }else if(!network.parentElement){document.body.prepend(network);}
  const help=network.querySelector("a");if(help)help.hidden=live();
 }
 function display(next){
  mountNetwork();clearTimeout(networkTimer);state=next;
  if(next==="idle"){network.hidden=true;return}
  const messages={
   offline:["You're offline","Check your internet connection before continuing."],
   reconnecting:["Reconnecting?","Checking the connection. Please wait."],
   unavailable:["Unable to reach InterviewCrest","The service or connection is unavailable. Try again shortly."],
   online:["Back online","Connection restored. You can continue."]
  };
  network.dataset.state=next;network.querySelector("#ic-network-title").textContent=messages[next][0];network.querySelector("#ic-network-text").textContent=messages[next][1];
  const retry=network.querySelector("button");retry.hidden=next==="online";retry.disabled=next==="reconnecting";network.hidden=false;
  if(next==="online")networkTimer=setTimeout(()=>display("idle"),3500);
 }
 function cancelProbe(){epoch++;inflight?.abort();inflight=null;clearTimeout(retryTimer);}
 function offline(){cancelProbe();attempts=0;display("offline");}
 async function check(announce=false){
  if(!navigator.onLine){offline();return}
  clearTimeout(retryTimer);if(inflight)return;
  if(announce||state==="offline"||state==="unavailable")display("reconnecting");
  const id=++epoch,controller=new AbortController();inflight=controller;
  const timeout=setTimeout(()=>controller.abort(),5000);
  try{
   const r=await fetch("/api/v1/health",{method:"GET",cache:"no-store",credentials:"same-origin",signal:controller.signal,headers:{"Accept":"application/json"}});
   if(!r.ok)throw Error("Health unavailable");
   const result=await r.json();if(result.status!=="ok")throw Error("Health unavailable");
   if(epoch!==id)return;
   attempts=0;
   if(state!=="idle")display("online");
  }catch{
   if(epoch!==id)return;
   if(!navigator.onLine){offline();return}
   display("unavailable");
   if(!document.hidden&&attempts<5){
    const delay=Math.min(30000,5000*2**attempts++);
    retryTimer=setTimeout(()=>check(true),delay);
   }
  }finally{clearTimeout(timeout);if(epoch===id)inflight=null}
 }
 window.ICCookieConsent=Object.freeze({allowsPreferences,open:()=>openCookie({force:true,focus:true})});
 window.ICSiteStatus=Object.freeze({check:()=>{attempts=0;return check(true)}});
 const init=()=>{mountNetwork();if(!navigator.onLine)offline();else check();openCookie();};
 if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
 document.addEventListener("click",event=>{
  if(event.target.closest("[data-ic-retry-page]")){location.reload();return;}
  if(event.target.closest("[data-ic-cookie-settings]")){openCookie({force:true,focus:true});}
 });
 addEventListener("offline",offline);
 addEventListener("online",()=>{cancelProbe();attempts=0;check(true);});
 addEventListener("resize",()=>{updateCookieGeometry();if(network&&!network.hidden)mountNetwork()},{passive:true});
 addEventListener("ic:public-mounted",()=>{mountNetwork();if(live())dismissCookie();else openCookie();updateCookieGeometry()});
 document.addEventListener("visibilitychange",()=>{if(!document.hidden&&state==="unavailable"){attempts=0;check(true)}});
 addEventListener("pagehide",()=>{cancelProbe();clearTimeout(networkTimer);});
 addEventListener("pageshow",event=>{if(event.persisted){mountNetwork();if(navigator.onLine)check();else offline();}});
})();
