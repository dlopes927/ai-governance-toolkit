// Small progressive enhancements. Every page works without JavaScript except the RACI cell toggle.

document.addEventListener("click", async (event) => {
  const cell = event.target.closest("button.raci[data-task]");
  if (cell && !cell.disabled) {
    const grid = cell.closest("[data-matrix]");
    const body = new URLSearchParams({ task_id: cell.dataset.task, role_id: cell.dataset.role });
    cell.disabled = true;
    try {
      const res = await fetch(`/raci/${grid.dataset.matrix}/cell`, { method: "POST", body });
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      cell.className = `raci ${data.value}`;
      cell.textContent = data.value || "·";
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
    } catch (err) {
      alert("Could not save that change. Reload the page and try again.");
    } finally {
      cell.disabled = false;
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
