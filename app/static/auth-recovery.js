const form = document.querySelector("#recovery-form");
const status = document.querySelector("#recovery-status");
const reset = form.dataset.mode === "reset";
const fragment = new URLSearchParams(location.hash.slice(1));
const token = reset ? fragment.get("token") : null;
if (reset && location.hash) history.replaceState(null,"",location.pathname);
const button = form.querySelector("button[type=submit]");
if (reset && !token) {
  button.disabled = true;
  status.textContent = "Open a valid password reset link to continue.";
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (button.disabled) return;
  const payload = {email:form.elements.email.value};
  if (reset) {
    if (form.elements.password.value !== form.elements.confirm.value) {
      status.textContent = "Passwords do not match.";
      return;
    }
    payload.token = token;
    payload.password = form.elements.password.value;
  }
  button.disabled = true;
  status.textContent = "Please wait...";
  try {
    const response = await fetch("/api/v1/auth/" + (reset ? "reset" : "forgot"), {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
    });
    if (response.ok) {
      if (reset) { location.assign("/login"); return; }
      status.textContent = "If eligible, your account will receive reset instructions. Local email delivery is simulated.";
    } else {
      status.textContent = response.status === 429 ? "Too many attempts. Try later." : "Unable to process request. Check your details or request a new link.";
    }
  } catch {
    status.textContent = "Connection unavailable. Try again.";
  } finally {
    if (reset) { form.elements.password.value = ""; form.elements.confirm.value = ""; }
    button.disabled = false;
  }
});
