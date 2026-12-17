// Small progressive enhancements. Pages work without JavaScript except the RACI cell toggle
// and the "New" dialogs on the dashboard.

const toastEl = document.getElementById("toast");
let toastTimer;
function toast(message) {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 1800);
}

// Filters apply as soon as they change; the Apply button is only for no-JS browsers.
document.querySelectorAll("form[data-autosubmit]").forEach((form) => {
  form.querySelectorAll("[data-nojs]").forEach((el) => el.remove());
  form.querySelectorAll("select").forEach((el) => el.addEventListener("change", () => form.requestSubmit()));
});

// Clicking the dimmed backdrop closes a dialog (Esc closes it natively).
document.querySelectorAll("dialog.modal").forEach((dialog) => {
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
});

document.addEventListener("click", async (event) => {
  const opener = event.target.closest("[data-open]");
  if (opener) {
    document.getElementById(opener.dataset.open)?.showModal();
    return;
  }
  const closer = event.target.closest("[data-close]");
  if (closer) {
    closer.closest("dialog")?.close();
    return;
  }

  const cell = event.target.closest("button.raci[data-task]");
  if (cell && !cell.disabled) {
    const grid = cell.closest("[data-matrix]");
    const body = new URLSearchParams({ task_id: cell.dataset.task, role_id: cell.dataset.role });
    cell.disabled = true;
    cell.classList.add("saving");
    try {
      const res = await fetch(`/raci/${grid.dataset.matrix}/cell`, { method: "POST", body });
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      cell.className = `raci ${data.value} flash`;
      cell.textContent = data.value || "·";
      cell.setAttribute("aria-label", cell.getAttribute("aria-label").replace(/: [^:]*$/, `: ${data.value || "blank"}`));
      setTimeout(() => cell.classList.remove("flash"), 600);
      const check = document.querySelector(`[data-check="${cell.dataset.task}"]`);
      check.replaceChildren(
        ...(data.issues.length
          ? data.issues.map((i) => {
              const span = document.createElement("span");
              span.className = `issue ${i.level}`;
              span.textContent = i.message;
              return span;
            })
          : [Object.assign(document.createElement("span"), { className: "ok", textContent: "OK" })])
      );
      document.getElementById("kpi-errors").textContent = data.summary.errors;
      document.getElementById("kpi-warnings").textContent = data.summary.warnings;
      document.getElementById("kpi-errors-box").className = `kpi ${data.summary.errors ? "bad" : "good"}`;
      toast("Saved");
    } catch (err) {
      cell.classList.remove("saving");
      toast("Couldn't save that change. Reload and try again.");
    } finally {
      cell.disabled = false;
      cell.classList.remove("saving");
    }
    return;
  }

  const copy = event.target.closest("[data-copy]");
  if (copy) {
    const text = document.getElementById(copy.dataset.copy).innerText;
    await navigator.clipboard.writeText(text);
    copy.textContent = "Copied";
    setTimeout(() => (copy.textContent = "Copy message"), 1500);
    return;
  }

  const confirmBtn = event.target.closest("[data-confirm]");
  if (confirmBtn && !window.confirm(confirmBtn.dataset.confirm)) {
    event.preventDefault();
  }
});
