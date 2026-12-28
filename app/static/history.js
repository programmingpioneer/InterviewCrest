const search = document.querySelector("#history-search");
const filters = [...document.querySelectorAll("#signal-filters button")];
const rows = [...document.querySelectorAll("article.session-row")];
let kind = "all";

function filterRows() {
  const phrase = search.value.trim().toLowerCase();
  let count = 0;
  for (const row of rows) {
    row.hidden = (kind !== "all" && row.dataset.kind !== kind) || !row.textContent.toLowerCase().includes(phrase);
    if (!row.hidden) count++;
  }
  document.querySelector("#history-empty").hidden = count > 0;
  document.querySelector("#match-count").textContent = count + (count === 1 ? " interview" : " interviews");
}
search.addEventListener("input", filterRows);
for (const button of filters) button.addEventListener("click", () => {
  kind = button.dataset.kind;
  for (const item of filters) item.setAttribute("aria-pressed", String(item === button));
  filterRows();
});
window.addEventListener("pageshow", filterRows);
