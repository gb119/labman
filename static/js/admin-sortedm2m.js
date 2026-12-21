"use strict";

document.addEventListener("DOMContentLoaded", () => {
    for (const panel of document.querySelectorAll(".field-accordion")) {
        const list = panel.querySelector(".sortedm2m-items");
        const addLink = panel.querySelector(".add-related");
        if (!list || !addLink || list.childElementCount) {
            continue;
        }
        // For an empty list, sortedm2m looks for a label beside the widget to identify the field.
        const label = document.createElement("label");
        label.hidden = true;
        label.htmlFor = addLink.id.replace(/^add_/, "") + "_0";
        list.parentElement.after(label);
    }
});

django.jQuery(() => {
    const dismiss = window.dismissAddRelatedObjectPopup;
    window.dismissAddRelatedObjectPopup = function (popup, newId, name, ...args) {
        // Django appends a popup index to the field ID. sortedm2m 4.x looks up the literal window name.
        const input = document.getElementById(popup.name.replace(/__\d+$/, ""));
        const list = input?.nextElementSibling;
        dismiss.call(this, popup, newId, name, ...args);

        if (!input?.closest(".field-accordion") || !list?.matches(".sortedm2m-items")) {
            return;
        }
        const choices = [...list.querySelectorAll('input[type="checkbox"]')];
        let choice = choices.find(checkbox => checkbox.value === String(newId));
        if (!choice) {
            choice = document.createElement("input");
            choice.type = "checkbox";
            choice.className = "sortedm2m";
            choice.id = `${input.id}_${choices.length}`;
            choice.value = newId;
            const label = document.createElement("label");
            label.append(choice, ` ${name}`);
            const row = document.createElement("li");
            row.className = "sortedm2m-item";
            row.append(label);
            list.append(row);
        }
        // Let the widget recalculate the submission from the checked items in their current order.
        choice.checked = true;
        choice.dispatchEvent(new Event("change", {bubbles: true}));
    };
});
