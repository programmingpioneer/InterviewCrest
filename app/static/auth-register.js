const form = document.querySelector("#connected-register");
const status = document.querySelector("#register-status");
form.addEventListener("submit", async event => {
  event.preventDefault();
  const button = form.querySelector("button[type=submit]");
  if (button.disabled) return;
  button.disabled = true;
  try {
    const email = form.elements.email.value;
    const response = await fetch("/api/v1/auth/register", {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({name:form.elements.name.value,email,password:form.elements.password.value})
    });
    if (!response.ok) {
      status.textContent = response.status === 429 ? "Too many attempts. Try later." : "Check your account details and try again.";
      return;
    }
    const result = await response.json();
    if (!Number.isSafeInteger(result.challenge_id)) {
      status.textContent = "If you already have an account, sign in. Verification recovery is not available in this preview.";
      return;
    }
    sessionStorage.setItem("ic_verification",JSON.stringify({email,challenge_id:result.challenge_id}));
    location.assign("/verify-email");
  } catch {
    status.textContent = "Unable to continue. Please try again.";
  } finally {
    form.elements.password.value = "";
    button.disabled = false;
  }
});
