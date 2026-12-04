(() => {
  const dialog = document.getElementById("delete-activity-dialog");
  if (!dialog || typeof dialog.showModal !== "function") return;

  const form = dialog.querySelector("[data-delete-activity-form]");
  const activityName = dialog.querySelector("[data-delete-activity-name]");
  const cancel = dialog.querySelector("[data-delete-activity-cancel]");
  const submit = form.querySelector("button[type=submit]");
  let trigger;

  document.querySelectorAll("[data-delete-activity]").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      trigger = link;
      activityName.textContent = link.dataset.deleteActivity;
      form.action = link.href;
      submit.disabled = false;
      dialog.showModal();
      cancel.focus();
    });
  });

  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => trigger?.focus());
  form.addEventListener("submit", () => { submit.disabled = true; });
})();
