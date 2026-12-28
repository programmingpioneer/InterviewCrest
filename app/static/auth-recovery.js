const form = document.querySelector("#recovery-form");
const status = document.querySelector("#recovery-status");
const reset = form.dataset.mode === "reset";
const fragment = new URLSearchParams(location.hash.slice(1));
const token = reset ? fragment.get("token") : null;
if (reset && location.hash) history.replaceState(null,"",location.pathname);
const button = form.querySelector("button[type=submit]");
const success = document.querySelector(reset ? "#reset-success-banner" : "#forgot-success-banner");
const errors = document.querySelector(reset ? "#reset-pw-err" : "#forgot-email-err");
function clearError() {
  errors.hidden = true;
  for (const input of form.querySelectorAll("[aria-invalid]")) input.removeAttribute("aria-invalid");
}
form.addEventListener("input", clearError);
for (const toggle of form.querySelectorAll(".pw-toggle")) {
  toggle.addEventListener("click", () => {
    const input = document.getElementById(toggle.dataset.target);
    const visible = input.type === "password";
    input.type = visible ? "text" : "password";
    toggle.setAttribute("aria-label", (visible ? "Hide " : "Show ") + (input.id === "confirm" ? "confirm password" : "new password"));
    toggle.setAttribute("aria-pressed", String(visible));
    toggle.querySelector("use")?.setAttribute("href", "/v2-static/ic-lucide-icons.svg#" + (visible ? "eye-off" : "eye"));
  });
}
if (reset && !token) {
  button.disabled = true;
  status.textContent = "This reset link is missing its verification token. Request a new password reset link.";
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (button.disabled) return;
  clearError();
  if (success) success.hidden = true;
  const payload = {email:form.elements.email.value};
  if (reset) {
    const pw = form.elements.password.value;
    if (pw !== form.elements.confirm.value || new TextEncoder().encode(pw).length > 72 || Array.from(pw).length < 12) {
      form.elements.confirm.setAttribute("aria-invalid", "true");
      errors.hidden = false;
      status.textContent = "Your passwords must match and contain at least 12 characters. Choose a shorter password if it exceeds the size limit.";
      form.elements.confirm.focus();
      return;
    }
    payload.token = token;
    payload.password = pw;
  }
  button.disabled = true;
  form.setAttribute("aria-busy","true");
  status.textContent = "Please wait...";
  try {
    const response = await fetch("/api/v1/auth/" + (reset ? "reset" : "forgot"), {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)
    });
    if (response.ok) {
      if (reset) {
        window.ICNotify?.next("success","Password updated","Sign in with your new password.");
        location.assign("/login"); return;
      }
      if (success) success.hidden = form.dataset.emailAvailable==="false";
      status.textContent = form.dataset.emailAvailable==="false" ? "Email recovery is temporarily unavailable. Try again later or contact support." : "If an account exists, check your inbox for reset instructions.";
    } else {
      status.textContent = window.ICErrors?.http(response.status,null,reset?"reset":"forgot")||"Unable to process request. Check your details or request a new link.";
    }
  } catch {
    status.textContent = window.ICErrors?.network(reset?"reset":"forgot")||"Connection unavailable. Check your connection and retry.";
  } finally {
    if (reset) {form.elements.password.value = "";form.elements.confirm.value = "";}
    button.disabled = false;
    form.removeAttribute("aria-busy");
  }
});
