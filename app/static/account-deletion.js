(() => {
  const steps=[...document.querySelectorAll('[data-delete-step]')];
  const reason=document.querySelector("#delete-reason");
  const status=document.querySelector("#delete-status");
  const start=document.querySelector("#delete-start");
  const confirm=document.querySelector("#delete-confirm");
  const resend=document.querySelector("#delete-resend");
  const digits=[...document.querySelectorAll("[data-delete-digit]")];
  let challenge=null, deadline=0, timer=null;
  const main=document.querySelector(".ic-deletion-page");
  function show(n){steps.forEach(s=>s.hidden=Number(s.dataset.deleteStep)!==n);status.textContent="";steps[n-1].querySelector("h2").setAttribute("tabindex","-1");steps[n-1].querySelector("h2").focus({preventScroll:true});}
  function clearDigits(){digits.forEach(d=>d.value="");}
  function tick(){const n=Math.max(0,Math.ceil((deadline-Date.now())/1000));resend.disabled=n>0;resend.textContent=n?"Resend ("+n+"s)":"Resend code";}
  async function post(path,payload){
    let response;
    try{response=await fetch("/api/v1/auth/deletion/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});}
    catch{throw Error(window.ICErrors?.network("deletion")||"Connection unavailable. Check your connection and retry.");}
    const data=await response.json().catch(()=>null);
    if(!response.ok)throw Error(window.ICErrors?.http(response.status,data?.detail,"deletion")||"Unable to process your request. Check your verification details and retry.");
    if(!data)throw Error("Could not confirm the request status. Contact support before submitting again.");
    return data;
  }
  async function issue(button){
    button.disabled=true;main.setAttribute("aria-busy","true");status.textContent="Requesting verification code...";
    try{
      const data=await post("request-code",{});
      challenge=data.challenge_id;clearDigits();document.querySelector("#confirm-delete-text").value="";
      show(2);
      document.querySelector("#delete-delivery").textContent=data.delivery==="simulated"?"Test verification: no email was sent.":data.delivery==="queued"?"Your code is queued for email delivery. Check your inbox shortly.":"A verification code was sent to your account email.";
      const preview=document.querySelector("#delete-preview");preview.hidden=!data.preview_code;preview.textContent=data.preview_code?"Disposable test code: "+data.preview_code:"";
      deadline=Date.now()+data.resend_in*1000;clearInterval(timer);timer=setInterval(tick,1000);tick();
    }catch(e){status.textContent=e.message;window.ICNotify?.error("Verification unavailable",e.message);}
    finally{main.removeAttribute("aria-busy");if(button===start)start.disabled=false;else tick();}
  }
  start.addEventListener("click",()=>issue(start));resend.addEventListener("click",()=>issue(resend));
  document.querySelector("#delete-cancel").addEventListener("click",()=>location.assign("/settings"));
  document.querySelector("#delete-back").addEventListener("click",()=>show(1));
  digits.forEach((d,i)=>{d.addEventListener("input",()=>{d.value=d.value.replace(/\D/g,"").slice(0,1);if(d.value&&i<digits.length-1)digits[i+1].focus();});d.addEventListener("keydown",e=>{if(e.key==="Backspace"&&!d.value&&i>0)digits[i-1].focus();});d.addEventListener("paste",e=>{const code=(e.clipboardData?.getData("text")||"").replace(/\D/g,"");if(code.length===6){e.preventDefault();digits.forEach((d,j)=>d.value=code[j]);digits[5].focus();}});});
  confirm.addEventListener("click",async()=>{
    const confirmation=document.querySelector("#confirm-delete-text").value;
    const code=digits.map(d=>d.value).join("");
    if(confirmation!=="DELETE"||!(/^\d{6}$/).test(code)||!challenge){status.textContent="Type DELETE and enter all six digits.";return;}
    confirm.disabled=true;main.setAttribute("aria-busy","true");status.textContent="Verifying request...";
    try{
      const data=await post("confirm",{confirmation,code,challenge_id:challenge,reason:reason.value});
      if(data.status!=="pending_review")throw Error("Could not confirm the request status. Contact support before submitting again.");
      clearInterval(timer);clearDigits();challenge=null;document.querySelector("#delete-preview").textContent="";
      document.querySelector("#delete-ticket").textContent=data.ticket_id;show(3);document.querySelectorAll(".ic-toast-error .ic-toast-dismiss").forEach(b=>b.click());window.ICNotify?.success("Request saved","Pending review. No account data has been deleted.");
    }catch(e){status.textContent=e.message;window.ICNotify?.error("Request not saved",e.message);}
    finally{main.removeAttribute("aria-busy");confirm.disabled=false;}
  });
})();
