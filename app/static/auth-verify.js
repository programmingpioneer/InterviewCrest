(() => {
  "use strict";
  const form=document.querySelector("#connected-verify"),status=document.getElementById("verify-status");
  if(!form||!status)return;
  const button=form.querySelector('button[type="submit"]'),panel=document.getElementById("panel-otp"),gate=document.getElementById("otp-no-challenge"),note=document.getElementById("otp-gate-message");
  const boxes=[...form.querySelectorAll(".otp-box")],email=document.getElementById("otp-target-email"),timer=document.getElementById("expiry-timer"),incomplete=document.getElementById("otp-incomplete-err");
  const invalid=document.getElementById("otp-invalid-banner"),invalidDetail=document.getElementById("otp-invalid-detail"),expiredBanner=document.getElementById("otp-expired-banner"),gateSignup=document.getElementById("otp-gate-signup");
  const spinner=document.getElementById("verify-spinner"),arrow=document.getElementById("verify-btn-arrow"),label=document.getElementById("verify-btn-label"),delivery=document.getElementById("otp-delivery-note");
  let challenge=null,interval,busy=false;
  try{challenge=JSON.parse(sessionStorage.getItem("ic_verification"))}catch{}
  const hasChallenge=()=>challenge&&typeof challenge.email==="string"&&typeof challenge.challenge_id==="string"&&/^[0-9a-f]{64}$/.test(challenge.challenge_id)&&Number.isFinite(challenge.expiresAt);
  const expired=()=>hasChallenge()&&challenge.expiresAt<=Date.now();
  const valid=()=>hasChallenge()&&!expired();
  function message(text,state="info"){status.textContent=text;status.dataset.state=state;}
  function sync(){form.elements.code.value=boxes.map(b=>b.value).join("");}
  function clearCells(){boxes.forEach(b=>{b.value="";b.removeAttribute("aria-invalid")});sync();}
  function hideGate(expired=false){
    clearInterval(interval);challenge=null;sessionStorage.removeItem("ic_verification");
    panel.hidden=true;gate.hidden=false;button.disabled=true;clearCells();message("");
    if(invalid)invalid.hidden=true;if(expiredBanner)expiredBanner.hidden=!expired;if(gateSignup)gateSignup.hidden=expired;note.hidden=expired;
    if(email)email.textContent="";
    note.textContent=expired?"Your verification code has expired. Return to Sign Up to request a new code.":"No active verification code. Return to Sign Up to request one.";
  }
  function tick(){
    if(!valid()){hideGate(expired());return}
    const left=Math.max(0,Math.ceil((challenge.expiresAt-Date.now())/1000));
    if(timer)timer.textContent=String(Math.floor(left/60)).padStart(2,"0")+":"+String(left%60).padStart(2,"0");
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
  if(!valid()){hideGate(expired());}
  else{
    panel.hidden=false;gate.hidden=true;email.textContent=challenge.email;button.disabled=false;
    if(/^[0-9]{6}$/.test(challenge.previewCode||"")){
      fill(challenge.previewCode,0,false);if(delivery)delivery.hidden=false;
      message("Test code is ready. Select Verify email to continue.");
    }
    tick();interval=setInterval(tick,1000);
  }
  form.addEventListener("submit",async e=>{
    e.preventDefault();if(busy)return;
    if(!valid()){hideGate(expired());return;}
    sync();
    if(!/^[0-9]{6}$/.test(form.elements.code.value)){
      if(incomplete)incomplete.hidden=false;
      const empty=boxes.find(b=>!b.value);if(empty){empty.setAttribute("aria-invalid","true");empty.focus();}
      return;
    }
    busy=true;button.disabled=true;form.setAttribute("aria-busy","true");
    if(spinner)spinner.hidden=false;if(arrow)arrow.hidden=true;if(label)label.textContent="Verifying code...";
    if(invalid)invalid.hidden=true;message("");
    try{
      const response=await fetch("/api/v1/auth/verify",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:challenge.email,challenge_id:challenge.challenge_id,code:form.elements.code.value})});
      if(response.ok){
        clearInterval(interval);sessionStorage.removeItem("ic_verification");challenge=null;
        window.ICNotify?.next("success","Email verified","You can now sign in.");location.assign("/login"+(window.ICAuthIntent||""));return;
      }
      if(!valid()){hideGate(expired());return;}
      if(response.status===400){
        clearCells();boxes.forEach(b=>b.setAttribute("aria-invalid","true"));
        if(invalid&&invalidDetail){invalidDetail.textContent="Invalid or expired code. Check the code or request a new one.";invalid.hidden=false;}
        else message("Invalid or expired code. Check the code or request a new one.","error");
        boxes[0]?.focus();
      }else message(window.ICErrors?.http(response.status,null,"verify")||"Verification could not complete. Check your code and try again.","error");
    }catch{if(valid())message(window.ICErrors?.network("verify")||"Connection unavailable. Check your connection and retry.","error");else hideGate(expired());}
    finally{
      busy=false;button.disabled=!valid();form.removeAttribute("aria-busy");
      if(spinner)spinner.hidden=true;if(arrow)arrow.hidden=false;if(label)label.textContent="Verify email";
    }
  });
  window.addEventListener("pageshow",e=>{if(e.persisted&&!sessionStorage.getItem("ic_verification"))hideGate();});
})();
