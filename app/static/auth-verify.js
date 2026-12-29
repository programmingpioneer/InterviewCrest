(() => {
  "use strict";
  const form=document.querySelector("#connected-verify"),status=document.getElementById("verify-status");
  if(!form||!status)return;
  const button=form.querySelector('button[type="submit"]'),panel=document.getElementById("panel-otp"),gate=document.getElementById("otp-no-challenge"),note=document.getElementById("otp-gate-message");
  const boxes=[...form.querySelectorAll(".otp-box")],email=document.getElementById("otp-target-email"),timer=document.getElementById("expiry-timer"),incomplete=document.getElementById("otp-incomplete-err");
  const invalid=document.getElementById("otp-invalid-banner"),invalidDetail=document.getElementById("otp-invalid-detail"),expiredBanner=document.getElementById("otp-expired-banner"),gateSignup=document.getElementById("otp-gate-signup");
  const spinner=document.getElementById("verify-spinner"),arrow=document.getElementById("verify-btn-arrow"),label=document.getElementById("verify-btn-label"),delivery=document.getElementById("otp-delivery-note"),resend=document.getElementById("otp-resend");
  let challenge=null,interval,busy=false,resending=false,waiting=false;
  try{challenge=JSON.parse(sessionStorage.getItem("ic_verification"))}catch{}
  const hasChallenge=()=>challenge&&typeof challenge.email==="string"&&typeof challenge.challenge_id==="string"&&/^[0-9a-f]{64}$/.test(challenge.challenge_id)&&Number.isFinite(challenge.expiresAt);
  const expired=()=>hasChallenge()&&challenge.expiresAt<=Date.now();
  const recoverable=()=>hasChallenge()&&challenge.expiresAt+86400000>Date.now();
  const valid=()=>hasChallenge()&&!expired();
  function message(text,state="info"){status.textContent=text;status.dataset.state=state;}
  function sync(){form.elements.code.value=boxes.map(b=>b.value).join("");}
  function clearCells(){boxes.forEach(b=>{b.value="";b.removeAttribute("aria-invalid")});sync();}
  function controls(){
    button.disabled=busy||resending||!valid();
    if(resend){resend.disabled=busy||resending||waiting||!recoverable();resend.textContent=resending?"Requesting code...":waiting?"Checking delivery...":"Resend code";}
  }
  function hideGate(wasExpired=false){
    clearInterval(interval);challenge=null;waiting=false;
    try{sessionStorage.removeItem("ic_verification")}catch{}
    panel.hidden=true;gate.hidden=false;controls();clearCells();message("");
    if(invalid)invalid.hidden=true;if(expiredBanner)expiredBanner.hidden=true;if(gateSignup)gateSignup.hidden=false;note.hidden=false;
    if(email)email.textContent="";
    note.textContent=wasExpired?"Your previous verification request is no longer active. Return to Sign Up to request a fresh code.":"No active verification code. Return to Sign Up to request one.";
  }
  function tick(){
    if(!recoverable()){if(!busy&&!resending)hideGate(expired());return;}
    const left=Math.max(0,Math.ceil((challenge.expiresAt-Date.now())/1000));
    if(timer)timer.textContent=String(Math.floor(left/60)).padStart(2,"0")+":"+String(left%60).padStart(2,"0");
    if(expiredBanner){
      if(!left&&expiredBanner.hidden){clearCells();if(incomplete)incomplete.hidden=true;if(invalid)invalid.hidden=true;}
      expiredBanner.hidden=!!left;
    }
    controls();
  }
  function fill(value,start=0,focus=true){
    const digits=String(value).replace(/[^0-9]/g,"").slice(0,6-start);
    for(let i=0;i<digits.length;i++)boxes[start+i].value=digits[i];
    sync();if(focus&&digits.length)boxes[Math.min(5,start+digits.length)].focus();
  }
  if(boxes.length===6){
    boxes[0].maxLength=6;
    boxes.forEach((box,i)=>{
      box.addEventListener("input",()=>{
        if(incomplete)incomplete.hidden=true;if(invalid)invalid.hidden=true;
        boxes.forEach(b=>b.removeAttribute("aria-invalid"));
        if(status.dataset.state==="error")message("");
        const digits=box.value.replace(/[^0-9]/g,"");
        if(digits.length>1){fill(digits,i);return;}
        box.value=digits.slice(0,1);sync();if(box.value&&i<5)boxes[i+1].focus();
      });
      box.addEventListener("paste",e=>{e.preventDefault();if(incomplete)incomplete.hidden=true;if(invalid)invalid.hidden=true;boxes.forEach(b=>b.removeAttribute("aria-invalid"));if(status.dataset.state==="error")message("");fill(e.clipboardData.getData("text"),i);});
      box.addEventListener("keydown",e=>{
        if(e.key==="Backspace"&&!box.value&&i>0){e.preventDefault();boxes[i-1].focus();boxes[i-1].value="";sync();}
        if(e.key==="ArrowLeft"&&i>0){e.preventDefault();boxes[i-1].focus();}
        if(e.key==="ArrowRight"&&i<5){e.preventDefault();boxes[i+1].focus();}
      });
    });
  }
  if(!recoverable()){hideGate(expired());}
  else{
    panel.hidden=false;gate.hidden=true;email.textContent=challenge.email;
    if(valid()&&/^[0-9]{6}$/.test(challenge.previewCode||"")){
      fill(challenge.previewCode,0,false);if(delivery)delivery.hidden=false;
      message("Test code is ready. Select Verify email to continue.");
    }
    tick();interval=setInterval(tick,1000);
  }
  const requestFor=(path,body,signal)=>fetch("/api/v1/auth/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),signal});
  function shownSent(){
    message("A new verification email was sent. Check your inbox and spam folder.");
    window.ICNotify?.success("Email sent","Your new verification code is on its way.");
  }
  async function watchDelivery(current){
    waiting=true;controls();
    try{
      // A queued job is not an email send. Observe only the matching job's
      // provider-accepted status, with a bounded number of requests.
      for(let i=0;i<6;i++){
        await new Promise(resolve=>setTimeout(resolve,2000));
        if(challenge!==current||!valid())return;
        const controller=new AbortController(),deadline=setTimeout(()=>controller.abort(),4000);
        let response;
        try{response=await requestFor("verification-delivery",{email:current.email,challenge_id:current.challenge_id},controller.signal);}
        finally{clearTimeout(deadline);}
        if(challenge!==current)return;
        if(!response.ok)break;
        const result=await response.json().catch(()=>({}));
        if(challenge!==current)return;
        if(result.delivery==="sent"){shownSent();return;}
        if(result.delivery==="failed"){message("The email could not be sent. Please request a new code in a moment.","error");return;}
        if(result.delivery!=="queued")break;
      }
      if(challenge===current)message("Delivery is not confirmed yet. Check your inbox or request another code.");
    }catch{
      if(challenge===current)message("Delivery is not confirmed yet. Check your connection and inbox.");
    }finally{waiting=false;controls();}
  }
  resend?.addEventListener("click",async()=>{
    if(busy||resending||waiting||!recoverable())return;
    resending=true;controls();message("Requesting a new code...");
    const previous=challenge;
    try{
      const response=await requestFor("resend-verification",{email:previous.email,challenge_id:previous.challenge_id});
      if(!response.ok){
        const text=response.status===429?"Too many code requests. Wait a few minutes before trying again.":
          response.status===400?"This verification request is no longer active. Use Change email or return to Sign Up to start again.":
          "Could not request a new code. Check your connection and try again.";
        message(text,"error");return;
      }
      const result=await response.json().catch(()=>({}));
      if(!/^[0-9a-f]{64}$/.test(result.challenge_id||"")||
        !Number.isFinite(result.expires_in)||result.expires_in<1||result.expires_in>600||
        !["queued","sent","simulated"].includes(result.delivery)){
        message("Could not confirm the new code request. Try again after a moment.","error");return;
      }
      challenge={email:previous.email,challenge_id:result.challenge_id,expiresAt:Date.now()+result.expires_in*1000};
      if(result.delivery==="simulated"&&/^[0-9]{6}$/.test(result.preview_code||""))challenge.previewCode=result.preview_code;
      let stored=true;
      try{sessionStorage.setItem("ic_verification",JSON.stringify(challenge))}catch{stored=false;}
      clearCells();if(incomplete)incomplete.hidden=true;if(invalid)invalid.hidden=true;
      if(delivery)delivery.hidden=result.delivery!=="simulated";
      if(challenge.previewCode)fill(challenge.previewCode,0,false);
      tick();
      if(result.delivery==="sent")shownSent();
      else if(result.delivery==="simulated"){
        message("A new test code is ready. No email was sent.");
        window.ICNotify?.info("Test code ready","No real email was sent.");
      }else{
        message("New code requested. Waiting for email delivery confirmation.");
        window.ICNotify?.info("Code requested","The email is queued. Check your inbox.");
        void watchDelivery(challenge);
      }
      if(!stored)window.ICNotify?.info("Keep this page open","Your browser could not retain the new verification request. Avoid refreshing until you verify.");
      boxes[0]?.focus();
    }catch{message("Connection unavailable. Check your connection and try again.","error");}
    finally{resending=false;tick();controls();}
  });
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(busy||resending)return;
    if(!valid()){tick();return;}
    sync();
    if(!/^[0-9]{6}$/.test(form.elements.code.value)){
      if(incomplete)incomplete.hidden=false;
      const empty=boxes.find(b=>!b.value);if(empty){empty.setAttribute("aria-invalid","true");empty.focus();}
      return;
    }
    busy=true;controls();form.setAttribute("aria-busy","true");
    if(spinner)spinner.hidden=false;if(arrow)arrow.hidden=true;if(label)label.textContent="Verifying code...";
    if(invalid)invalid.hidden=true;message("");
    try{
      const response=await requestFor("verify",{email:challenge.email,challenge_id:challenge.challenge_id,code:form.elements.code.value});
      if(response.ok){
        clearInterval(interval);sessionStorage.removeItem("ic_verification");challenge=null;
        window.ICNotify?.next("success","Email verified","You can now sign in.");location.assign("/login"+(window.ICAuthIntent||""));return;
      }
      if(!valid()){tick();return;}
      if(response.status===400){
        clearCells();boxes.forEach(b=>b.setAttribute("aria-invalid","true"));
        if(invalid&&invalidDetail){invalidDetail.textContent="Invalid or expired code. Check the code or request a new one.";invalid.hidden=false;}
        else message("Invalid or expired code. Check the code or request a new one.","error");
        boxes[0]?.focus();
      }else message(window.ICErrors?.http(response.status,null,"verify")||"Verification could not complete. Check your code and try again.","error");
    }catch{if(valid())message(window.ICErrors?.network("verify")||"Connection unavailable. Check your connection and retry.","error");else tick();}
    finally{
      busy=false;controls();form.removeAttribute("aria-busy");
      if(spinner)spinner.hidden=true;if(arrow)arrow.hidden=false;if(label)label.textContent="Verify email";
    }
  });
  window.addEventListener("pageshow",e=>{if(e.persisted&&!sessionStorage.getItem("ic_verification"))hideGate();});
})();
