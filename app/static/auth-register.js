const form = document.querySelector("#connected-register");
const status = document.querySelector("#register-status");
const button = form.querySelector("button[type=submit]");
const message = (text, state="info") => {
  status.textContent=text;status.dataset.state=state;
  status.classList.toggle("text-danger",state==="error");status.classList.toggle("text-ink-muted",state!=="error");
};
async function request(path, data, timeout=10000){
  const controller=new AbortController(),deadline=setTimeout(()=>controller.abort(),timeout);
  try{return await fetch("/api/v1/auth/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),signal:controller.signal});}
  finally{clearTimeout(deadline);}
}
const unavailable="Could not start email verification. Check your email address or sign in if you already have an account. If the problem continues, contact support.";
form.addEventListener("submit", async event => {
  event.preventDefault();
  if(button.disabled||form.dataset.registrationLeaving==="true")return;
  button.disabled=true;form.setAttribute("aria-busy","true");
  let leaving=false;
  try{
    message("Requesting your verification code...");
    const email=form.elements.email.value;
    const response=await request("register",{name:form.elements.name.value,email,password:form.elements.password.value});
    if(!response.ok){message(window.ICErrors?.http(response.status,null,"register")||"Registration could not complete. Check your details and try again.","error");return;}
    const result=await response.json().catch(()=>({}));
    if(!/^[0-9a-f]{64}$/.test(result.challenge_id||"")||!Number.isFinite(result.expires_in)||result.expires_in<1||result.expires_in>600){message(unavailable,"error");return;}
    const pending={email,challenge_id:result.challenge_id,expiresAt:Date.now()+result.expires_in*1000};
    if(form.dataset.durableVerification==="true"){
      // A generic accepted result may be a decoy for an ineligible mailbox.
      // Confirm the opaque handle through the existing ownership-bound endpoint.
      message("Checking your verification request...");
      const confirmed=await request("verification-delivery",{email,challenge_id:result.challenge_id},5000);
      if(!confirmed.ok){message(confirmed.status===400?unavailable:"Could not confirm your verification request. Check your connection and try again.","error");return;}
      const delivery=await confirmed.json().catch(()=>({}));
      if(!["queued","sent","failed"].includes(delivery.delivery)){message(unavailable,"error");return;}
      pending.delivery=delivery.delivery;
    }else if(/^[0-9]{6}$/.test(result.preview_code||""))pending.previewCode=result.preview_code;
    try{sessionStorage.setItem("ic_verification",JSON.stringify(pending));}catch{message("Your browser could not keep the verification request. Allow site storage, then request a new code.","error");return;}
    // Keep the completed form stable until navigation. Clearing the password
    // while the button is re-enabled re-runs validation and flashes a false error.
    leaving=true;form.dataset.registrationLeaving="true";
    message("Opening email verification...");
    if(pending.delivery==="sent")window.ICNotify?.next("success","Email sent","Your verification code is on its way.");
    window.addEventListener("pagehide",()=>{form.elements.password.value="";},{once:true});
    location.assign("/verify-email"+(window.ICAuthIntent||""));
  }catch{message(window.ICErrors?.network("register")||"Connection unavailable. Check your connection and retry.","error");}
  finally{if(!leaving){button.disabled=false;form.removeAttribute("aria-busy");}}
});
window.addEventListener("pageshow",event=>{if(event.persisted&&form.dataset.registrationLeaving==="true"){
  delete form.dataset.registrationLeaving;delete form.elements.password.dataset.touched;button.disabled=false;form.removeAttribute("aria-busy");message("");
}});
