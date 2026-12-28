(() => {
 const start = (signal) => {

  const controls = document.querySelectorAll("button.bookmark");
  if (location.hash === "#bookmark") {
    window.addEventListener("pageshow", () => {
      const target = Array.from(controls).find(button => button.getClientRects().length);
      target?.focus();
    }, {once: true,signal});
  }
  for (const button of controls) {
    button.addEventListener("click", async () => {
      const key = button.dataset.key;
      const enabled = button.getAttribute("aria-pressed") !== "true";
      button.disabled = true;
      try {
        const response = await fetch("/api/v1/learning-state/guides/" + key, {
          method: "PUT", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({enabled}), signal: AbortSignal.timeout(12000)
        });
        if(signal.aborted)return;
        if (response.status === 401) {
          location.assign("/login?guide=" + encodeURIComponent(key));
          return;
        }
        if (!response.ok) throw new Error();
        for (const control of controls) {
          if (control.dataset.key !== key) continue;
          control.setAttribute("aria-pressed", String(enabled));
          control.querySelector("span").textContent = enabled ? "Saved" : "Save topic";
        }
        if (!enabled && button.closest(".saved-guides")) location.reload();
      } catch {
        const error = document.createElement("p");
        error.setAttribute("role", "alert");
        error.textContent = "Could not change bookmark. Try again.";
        button.after(error);
      } finally {
        button.disabled = false;
      }
    });
  }
  window.addEventListener("pageshow", event => {
    if (event.persisted) location.reload();
  },{signal});

 };
 const registry=window.ICPageInitializers ||= new Map();
 registry.set("/v2-static/guide-bookmarks.js",start);
 if(!document.documentElement.hasAttribute("data-ic-loading")) {
  const scope=window.ICPageScope ||= new AbortController();
  start(scope.signal);
 }
})();
