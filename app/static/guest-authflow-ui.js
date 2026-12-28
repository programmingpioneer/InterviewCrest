(() => {
 "use strict";
 const button=document.getElementById("toggle-password"),password=document.getElementById("password");
 if(button&&password)button.addEventListener("click",()=>{const show=password.type==="password";password.type=show?"text":"password";button.setAttribute("aria-pressed",String(show));button.setAttribute("aria-label",show?"Hide password":"Show password");button.querySelector(".ic-eye-open").hidden=show;button.querySelector(".ic-eye-closed").hidden=!show;});
 const menu=document.getElementById("m-menu"),toggle=document.getElementById("m-menu-btn");
 if(menu&&toggle){const close=()=>{menu.hidden=true;toggle.setAttribute("aria-expanded","false");};toggle.addEventListener("click",()=>{menu.hidden=!menu.hidden;toggle.setAttribute("aria-expanded",String(!menu.hidden));});menu.addEventListener("click",e=>{if(e.target.closest("a"))close();});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){close();toggle.focus();}});}
 // Keep the backend's existing canonical code field and real six-cell input experience in sync.
 const code=document.getElementById("code"),boxes=[...document.querySelectorAll(".otp-box")],email=document.getElementById("otp-target-email");
 if(!code||boxes.length!==6)return;
 let challenge;try{challenge=JSON.parse(sessionStorage.getItem("ic_verification")||"null");}catch{}
 if(challenge&&typeof challenge.email==="string"&&typeof challenge.challenge_id==="string"&&/^[0-9a-f]{64}$/.test(challenge.challenge_id))email.textContent=challenge.email;
 function sync(){code.value=boxes.map(b=>b.value).join("");}
 function fill(value,start=0){const digits=String(value).replace(/[^0-9]/g,"").slice(0,6-start);for(let i=0;i<digits.length;i++)boxes[start+i].value=digits[i];sync();if(digits.length)boxes[Math.min(5,start+digits.length)].focus();}
 function fromCanonical(){const val=code.value;if(/^[0-9]{6}$/.test(val))boxes.forEach((b,i)=>b.value=val[i]);else if(!val)boxes.forEach(b=>b.value="");}
 boxes.forEach((b,index)=>{
  b.addEventListener("input",()=>{const val=b.value.replace(/[^0-9]/g,"");if(val.length>1){fill(val,index);return;}b.value=val.slice(0,1);sync();if(b.value&&index<5)boxes[index+1].focus();});
  b.addEventListener("paste",e=>{e.preventDefault();fill(e.clipboardData.getData("text"),index);});
  b.addEventListener("keydown",e=>{if(e.key==="Backspace"&&!b.value&&index>0){e.preventDefault();boxes[index-1].focus();boxes[index-1].value="";sync();}if(e.key==="ArrowLeft"&&index>0)boxes[index-1].focus();if(e.key==="ArrowRight"&&index<5)boxes[index+1].focus();});
 });
 boxes[0].maxLength=6;
 code.form.addEventListener("submit",sync,true);
 // auth-verify.js runs in the same deferred script sequence and may fill disposable preview code.
 document.addEventListener("DOMContentLoaded",()=>{fromCanonical();const status=document.getElementById("verify-status");if(status)new MutationObserver(()=>setTimeout(fromCanonical,0)).observe(status,{childList:true,characterData:true,subtree:true});});
})();
