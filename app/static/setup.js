"use strict";
const form=document.getElementById("setup-form");
const summary=document.getElementById("setup-summary");
const fields=[["engine","Interview engine"],["role","Role"],["level","Experience"],["type","Interview type"],["language","Language"],["mode","Mode"]];
function render(){
  summary.replaceChildren();
  for(const [id,label] of fields){
    const term=document.createElement("dt");
    const value=document.createElement("dd");
    term.textContent=label;
    const field=form.elements.namedItem(id);
    if(!field)continue;
    value.textContent=field.selectedOptions?.[0]?.textContent || "Not selected";
    summary.append(term,value);
  }
}
form.addEventListener("change",render);
form.addEventListener("submit",event=>event.preventDefault());
render();
