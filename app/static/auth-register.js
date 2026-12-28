const form = document.querySelector("#connected-register");
const status = document.querySelector("#register-status");
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector("button[type=submit]");
  if (button.disabled) return;
  button.disabled = true;
  form.setAttribute("aria-busy","true");
  try {
    status.textContent = "Requesting your verification code...";
    const email = form.elements.email.value;
    const response = await fetch("/api/v1/auth/register", {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({name:form.elements.name.value,email,password:form.elements.password.value})
    });
    if (!response.ok) {
      status.textContent = window.ICErrors?.http(response.status,null,"register") || "Registration could not complete. Check your details and try again.";
      return;
    }
    const result = await response.json().catch(()=>({}));
    if (!/^[0-9a-f]{64}$/.test(result.challenge_id || "")) {
      status.textContent = "Could not start email verification. Try again after a moment, or contact support if it persists.";
      return;
    }
    const pending = {email,challenge_id:result.challenge_id,expiresAt:Date.now()+Math.min(600,Number(result.expires_in)||600)*1000};
    if (/^[0-9]{6}$/.test(result.preview_code || "")) pending.previewCode = result.preview_code;
    try{sessionStorage.setItem("ic_verification",JSON.stringify(pending));}catch{status.textContent="Your browser could not keep the verification request. Allow site storage, then request a new code.";return;}
    window.ICNotify?.next("success","Verification ready","Continue to verify your email.");location.assign("/verify-email"+(window.ICAuthIntent||""));
  } catch {
    status.textContent = window.ICErrors?.network("register") || "Connection unavailable. Check your connection and retry.";
  } finally {
    form.elements.password.value = "";
    button.disabled = false;
    form.removeAttribute("aria-busy");
  }
});
