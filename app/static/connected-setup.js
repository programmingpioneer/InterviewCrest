const setup = document.querySelector("#setup-form");
const role = setup.elements.role;
const start = setup.querySelector("button[type=submit]");
const notice = document.querySelector("#setup-status");
let pending = null;
async function loadCategories() {
  try {
    const response = await fetch("/api/v1/interviews/categories");
    if (response.status === 401) { location.assign("/login"); return; }
    if (!response.ok) throw Error();
    const categories = await response.json();
    role.replaceChildren();
    for (const category of categories) role.add(new Option(category.name, String(category.id)));
    role.dispatchEvent(new Event("change",{bubbles:true}));
    start.disabled = !categories.length;
    notice.textContent = categories.length ? "" : "No interview categories configured.";
  } catch { notice.textContent = "Unable to load roles. Reload to retry."; }
}
setup.addEventListener("submit", async event => {
  event.preventDefault();
  if (start.disabled) return;
  const payload = {category_id:Number(role.value),level:setup.elements.level.value,language:"en"};
  const endpoint=setup.elements.engine?.value==="adaptive"?"/api/v1/adaptive-interviews":"/api/v1/interviews";
  const body=JSON.stringify(payload);
  const fingerprint=endpoint+":"+body;
  if (!pending || pending.fingerprint !== fingerprint) pending = {fingerprint,key:crypto.randomUUID()};
  start.disabled = true;
  const controls=Array.from(setup.querySelectorAll("select"));
  controls.forEach(control=>control.disabled=true);
  notice.textContent="Creating your practice session...";
  start.textContent="Starting practice...";
  try {
    const response = await fetch(endpoint, {method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":pending.key},body:body});
    if (response.status === 401) { location.assign("/login"); return; }
    if (!response.ok) { notice.textContent = response.status === 429 ? "Practice limit reached. Try later." : "Unable to create session. Retry with the same selections."; return; }
    const session = await response.json();
    location.assign("/interview/room/"+session.id);
    pending = null;
    start.textContent = "Session saved";
    return;
  } catch { notice.textContent = "Connection unavailable. Retry with the same selections."; }
  finally { if (pending) { start.disabled=false; start.textContent="Start practice"; controls.forEach(control=>control.disabled=false); } }
});
loadCategories();
