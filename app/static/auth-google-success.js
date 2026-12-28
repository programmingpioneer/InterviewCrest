/* Loaded only on the server-confirmed successful OAuth callback document.
   Use the same one-time, short-lived notice as password sign-in. */
(() => {
  "use strict";
  if (location.pathname !== "/api/v1/auth/google/callback") return;
  try {
    const channel = new BroadcastChannel("ic:auth-state");
    channel.postMessage("changed");
    channel.close();
  } catch {}

  try {
    sessionStorage.setItem("ic:next-notice", JSON.stringify({
      kind: "success", title: "Signed in successfully",
      message: "Welcome to InterviewCrest.", until: Date.now() + 20000
    }));
  } catch {}
})();
