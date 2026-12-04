/* Aprimoramento opcional: os formulários também funcionam sem JavaScript. */
"use strict";
const app = document.querySelector("#counter-app");
const picker = document.querySelector("#activity-picker");
if (picker) {
  picker.querySelector("select").addEventListener("change", () => picker.requestSubmit());
  picker.querySelector("button").hidden = true;
}
if (app && window.crypto?.randomUUID) {
  const errorBox = document.querySelector("#counter-error");
  const status = document.querySelector("#sync-status");
  let busy = false;
  let uncertain = false;
  function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  }
  async function sync() {
    const response = await fetch(app.dataset.snapshot, {cache: "no-store", headers: {Accept: "application/json"}});
    if (!response.ok || response.redirected) throw new Error("Não foi possível atualizar. Confira sua conexão e seu acesso.");
    const data = await response.json();
    if (data.date !== app.dataset.date || data.cards.map((card) => card.id).join(",") !== app.dataset.activityIds) {
      window.location.reload();
      return;
    }
    for (const card of data.cards) {
      const element = app.querySelector(`[data-id="${card.id}"]`);
      if (!element) continue;
      element.querySelector("[data-count]").textContent = card.total;
      element.querySelector(".count-minus").disabled = !card.can_undo;
    }
    document.querySelector("#daily-total").textContent = data.total;
    status.textContent = "Atualizado agora · contagem compartilhada";
  }
  app.addEventListener("submit", async (event) => {
    const form = event.target.closest(".count-form");
    if (!form || !event.submitter) return;
    event.preventDefault();
    if (busy || uncertain) return;
    const body = new FormData(form);
    body.set("delta", event.submitter.value);
    busy = true;
    errorBox.hidden = true;
    app.querySelectorAll("button").forEach((button) => { button.disabled = true; });
    if (picker) picker.querySelectorAll("select, button").forEach((control) => { control.disabled = true; });
    try {
      const response = await fetch(form.action, {method: "POST", body, headers: {Accept: "application/json"}});
      if (response.redirected) throw new Error("Sua sessão expirou. Atualize a página e entre novamente.");
      const data = await response.json();
      if (!response.ok) {
        if (response.status >= 500) throw new Error(data.error);
        showError(data.error || "Não foi possível registrar. Atualize a página.");
      }
      form.elements.operation_id.value = crypto.randomUUID();
      await sync();
    } catch (error) {
      // Uma resposta perdida pode ter sido gravada. Evita um novo envio acidental.
      uncertain = true;
      showError(`${error.message} Atualize a página para conferir o total antes de continuar.`);
    } finally {
      busy = false;
      if (!uncertain) app.querySelectorAll(".count-plus").forEach((button) => { button.disabled = false; });
      else app.querySelectorAll("button").forEach((button) => { button.disabled = true; });
      if (picker && !uncertain) picker.querySelectorAll("select, button").forEach((control) => { control.disabled = false; });
    }
  });
  setInterval(async () => {
    if (busy || uncertain || document.hidden) return;
    busy = true;
    try { await sync(); } catch { status.textContent = "Sem atualização · confira sua conexão"; }
    finally { busy = false; }
  }, 10000);
}
