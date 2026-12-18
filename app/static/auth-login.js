const form = document.querySelector("#connected-login");
const status = document.querySelector("#login-status");
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector("button[type=submit]");
  if (button.disabled) return;
  button.disabled = true;
  status.textContent = "Signing in...";
  try {
    const response = await fetch("/api/v1/auth/login", {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({email: form.email.value, password: form.password.value})
    });
    if (response.ok) { location.assign("/dashboard"); return; }
    status.textContent = response.status === 429 ? "Too many attempts. Try again later." : "Sign-in failed. Check your credentials and verification status.";
  } catch {
    status.textContent = "Connection unavailable. Please try again.";
  } finally {
    form.password.value = "";
    button.disabled = false;
  }
});
