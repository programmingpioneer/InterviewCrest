const logout = document.querySelector("#logout");
logout.addEventListener("click", async () => {
  logout.disabled = true;
  try {
    const response = await fetch("/api/v1/auth/logout", {method:"POST",credentials:"same-origin"});
    if (response.ok) { location.assign("/login"); return; }
    document.querySelector("#logout-status").textContent = "Unable to sign out. Try again.";
  } catch {
    document.querySelector("#logout-status").textContent = "Connection unavailable.";
  } finally { logout.disabled = false; }
});
