const form = document.querySelector("#connected-login");
const status = document.querySelector("#login-status");
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector("button[type=submit]");
  if (button.disabled) return;
  button.disabled = true;
  form.setAttribute("aria-busy","true");
  status.textContent = "Signing in...";
  try {
    const response = await fetch("/api/v1/auth/login", {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({email: form.email.value, password: form.password.value, remember_me: form.elements.remember_me ? form.elements.remember_me.checked : true})
    });
    if (response.ok) { window.ICNotify?.next("success","Signed in","Welcome back to InterviewCrest.");window.ICAuthStateChanged?.();const dest=form.dataset.destination || "/"; const guide=dest.match(/^\/learning-hub\/([a-z0-9-]+\/[a-z0-9-]+)#bookmark$/); location.assign(guide?"/v2-static/public-guides/"+guide[1]+".html#bookmark":dest); return; }
    status.textContent = window.ICErrors?.http(response.status,null,"login") || "Sign-in could not complete. Check your email and password and try again.";
  } catch {
    status.textContent = window.ICErrors?.network("login") || "Connection unavailable. Check your connection and retry.";
  } finally {
    form.password.value = "";
    button.disabled = false;
    form.removeAttribute("aria-busy");
  }
});
