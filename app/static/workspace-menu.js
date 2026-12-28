const toggle = document.querySelector("#history-menu"), menu = document.querySelector("#history-nav");
function showMenu(open) {
  menu.hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
  toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
}
toggle.addEventListener("click", () => showMenu(menu.hidden));
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !menu.hidden) { showMenu(false); toggle.focus(); }
});
matchMedia("(min-width:1024px)").addEventListener("change", () => showMenu(false));
