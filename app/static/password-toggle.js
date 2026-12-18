"use strict";
for (const toggle of document.querySelectorAll("[data-password-toggle]")) {
 const fields = Array.from(toggle.closest("fieldset").querySelectorAll("input[type=password]"));
 toggle.addEventListener("change", () => { for(const field of fields) field.type = toggle.checked ? "text" : "password"; });
}
