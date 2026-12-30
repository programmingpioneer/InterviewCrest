(() => {
 "use strict";
 const $=id=>document.getElementById(id),form=$("connected-register");if(!form)return;
 const name=$("full-name"),email=$("email-address"),pw=$("password-input"),terms=$("agree-terms");
 const passwordValid=()=>[...pw.value].length>=12&&new TextEncoder().encode(pw.value).length<=72;
 const checks=[
  [name,$("name-error"),$("name-valid-icon"),()=>name.value.trim().length>=2&&name.value.length<=120&&!/[\x00-\x1f]/.test(name.value)],
  [email,$("email-error"),$("email-valid-icon"),()=>!!email.value.trim()&&email.validity.valid],
  [pw,$("pw-error"),null,passwordValid],
  [terms,$("terms-error"),null,()=>terms.checked]
 ];
 function validate(showAll=false){
  if(form.dataset.registrationLeaving==="true")return null;
  let first=null;
  for(const [field,msg,icon,valid] of checks){
   const pass=valid(),show=showAll||field.dataset.touched==="true";
   msg.hidden=pass||!show;
   if(icon)icon.hidden=!pass;
   field.setAttribute("aria-invalid",String(!pass&&show));
   const descriptions=(field.getAttribute("aria-describedby")||"").split(/\s+/).filter(id=>id&&id!==msg.id);
   if(show&&!pass)descriptions.push(msg.id);
   if(descriptions.length)field.setAttribute("aria-describedby",descriptions.join(" "));else field.removeAttribute("aria-describedby");
   if(!pass&&!first)first=field;
  }
  const rule=$("password-rules");
  rule.textContent=pw.value&&new TextEncoder().encode(pw.value).length>72?"Choose a shorter password.":passwordValid()?"Password requirements met.":"Use at least 12 characters.";
  rule.style.color=passwordValid()?"#006a61":"";
  return first;
 }
 for(const [field] of checks){field.addEventListener("blur",()=>{field.dataset.touched="true";validate();});field.addEventListener("input",()=>validate());field.addEventListener("change",()=>validate());}
 $("toggle-pw-btn").addEventListener("click",()=>{const show=pw.type==="password";pw.type=show?"text":"password";$("toggle-pw-btn").setAttribute("aria-pressed",String(show));$("toggle-pw-btn").setAttribute("aria-label",show?"Hide password":"Show password");$("toggle-pw-icon").textContent=show?"visibility_off":"visibility";});
 form.addEventListener("submit",e=>{const first=validate(true);if(first){e.preventDefault();e.stopImmediatePropagation();first.focus();return;}if(pw.type==="text")$("toggle-pw-btn").click();},true);
 new MutationObserver(()=>{if(!form.querySelector("button[type=submit]").disabled)validate();}).observe(form.querySelector("button[type=submit]"),{attributes:true,attributeFilter:["disabled"]});
 validate();
})();
