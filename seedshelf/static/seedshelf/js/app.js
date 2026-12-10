/* Seedshelf staff and public pages: small progressive enhancements. Everything works without it. */
(() => {
  "use strict";
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  // Dismiss flash messages.
  document.addEventListener("click", (event) => {
    const close = event.target.closest("[data-dismiss]");
    if (close) close.closest(".flash")?.remove();
  });

  // Mobile navigation.
  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-toggle-nav]")) {
      document.body.classList.toggle("nav-open");
    } else if (document.body.classList.contains("nav-open") && !event.target.closest(".sidebar")) {
      document.body.classList.remove("nav-open");
    }
  });

  // Filters that submit on change.
  for (const select of $$("select[data-autosubmit]")) {
    select.addEventListener("change", () => select.form.requestSubmit());
  }

  // Confirm destructive actions.
  for (const form of $$("form[data-confirm]")) {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  }

  // Print buttons.
  for (const button of $$("[data-print]")) button.addEventListener("click", () => window.print());

  // Guided return form: show crop questions only when seed came back, and
  // follow-up questions only when their condition is met.
  const returnForm = document.querySelector("[data-return-form]");
  if (returnForm) {
    const valueOf = (name) => {
      const checked = returnForm.querySelector(`[name="${name}"]:checked`);
      return checked ? checked.value : "";
    };
    const update = () => {
      const seed = valueOf("outcome") === "seed";
      for (const block of $$("[data-seed-only]", returnForm)) block.hidden = !seed;
      for (const input of $$("[data-show-if]", returnForm)) {
        const [key, value] = input.dataset.showIf.split("=");
        const wrap = input.closest(".question");
        if (wrap) wrap.hidden = !seed || valueOf(`q_${key}`) !== value;
      }
    };
    returnForm.addEventListener("change", update);
    update();
  }

  // Germination count stepper and live seed dots.
  for (const button of $$("[data-step]")) {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      const max = Number(input.max || 1000);
      const next = Math.min(max, Math.max(0, Number(input.value || 0) + Number(button.dataset.step)));
      input.value = next;
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
  }

  // Label queue: select all, format help, and "mark as printed" uses the selection.
  const labelForm = document.querySelector("[data-label-form]");
  if (labelForm) {
    const boxes = () => $$('input[type="checkbox"][name="lot"]');
    const selectAll = document.querySelector("[data-select-all]");
    if (selectAll) {
      selectAll.checked = boxes().every((box) => box.checked);
      selectAll.addEventListener("change", () => boxes().forEach((box) => (box.checked = selectAll.checked)));
    }
    const formatSelect = labelForm.querySelector("[data-format-select]");
    const syncFormat = () => {
      const option = formatSelect.selectedOptions[0];
      for (const help of $$("[data-format-help]")) help.hidden = help.dataset.formatHelp !== formatSelect.value;
      for (const field of $$("[data-sheet-only]")) field.hidden = option.dataset.kind !== "sheet";
    };
    formatSelect.addEventListener("change", syncFormat);
    syncFormat();
    const markForm = document.querySelector("[data-mark-printed]");
    markForm?.addEventListener("submit", () => {
      $$('input[name="lot"]', markForm).forEach((input) => input.remove());
      for (const box of boxes().filter((b) => b.checked)) {
        const hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.name = "lot";
        hidden.value = box.value;
        markForm.append(hidden);
      }
    });
  }
})();
