const form = document.querySelector("#connected-verify");
const status = document.querySelector("#verify-status");
let challenge;
try { challenge = JSON.parse(sessionStorage.getItem("ic_verification")); } catch {}
const button = form.querySelector('button[type="submit"]');
if (!challenge || !Number.isSafeInteger(challenge.challenge_id) || typeof challenge.email !== "string") {
  button.disabled = true;
  status.textContent = "No pending verification. Return to registration.";
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (button.disabled) return;
  button.disabled = true;
  try {
    const response = await fetch("/api/v1/auth/verify", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({...challenge,code:form.elements.code.value})
    });
    if (response.ok) {
      sessionStorage.removeItem("ic_verification");
      location.assign("/login");
      return;
    }
    status.textContent = response.status === 429 ? "Too many attempts. Try later." : "Invalid or expired code.";
  } catch {
    status.textContent = "Connection unavailable. Try again.";
  } finally {
    form.elements.code.value = "";
    button.disabled = false;
  }
});
