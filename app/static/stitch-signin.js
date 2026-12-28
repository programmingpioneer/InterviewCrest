(() => {
 "use strict";
 const $=id=>document.getElementById(id),form=$("connected-login");if(!form)return;
 const email=$("signin-email"),pw=$("signin-pw"),button=$("signin-submit-btn"),banner=$("auth-error-banner"),status=$("login-status");
 const fields=[[email,$("signin-email-err"),()=>!!email.value.trim()&&email.validity.valid],[pw,$("signin-pw-err"),()=>!!pw.value&&new TextEncoder().encode(pw.value).length<=72]];
 function validate(showAll=false){let first=null;for(const [field,msg,valid] of fields){const pass=valid(),show=showAll||field.dataset.touched==="true";msg.hidden=pass||!show;if(show)field.setAttribute("aria-invalid",String(!pass));else field.removeAttribute("aria-invalid");if(!pass&&!first)first=field;}$("signin-email-valid").hidden=!fields[0][2]();return first;}
 for(const [field] of fields){field.addEventListener("blur",()=>{field.dataset.touched="true";validate();});field.addEventListener("input",()=>{validate();banner.hidden=true;});}
 $("toggle-signin-pw").addEventListener("click",()=>{const show=pw.type==="password";pw.type=show?"text":"password";$("toggle-signin-pw").setAttribute("aria-pressed",String(show));$("toggle-signin-pw").setAttribute("aria-label",show?"Hide password":"Show password");$("toggle-signin-pw-icon").textContent=show?"visibility_off":"visibility";});
 form.addEventListener("submit",e=>{const first=validate(true);if(first){e.preventDefault();e.stopImmediatePropagation();first.focus();return;}if(pw.type==="text")$("toggle-signin-pw").click();banner.hidden=true;},true);
 const original=$("signin-btn-label").textContent;function sync(){const busy=button.disabled; $("signin-spinner").hidden=!busy;$("signin-btn-arrow").hidden=busy;$("signin-btn-label").textContent=busy?"Signing in...":original;const msg=status.textContent.trim();banner.hidden=busy||!msg||msg==="Signing in..."||msg==="Check your credentials and verification status.";}
 new MutationObserver(sync).observe(button,{attributes:true,attributeFilter:["disabled"]});
 new MutationObserver(sync).observe(status,{childList:true,characterData:true,subtree:true});
 validate();sync();
})();
