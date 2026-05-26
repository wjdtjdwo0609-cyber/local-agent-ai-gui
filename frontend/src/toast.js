// 토스트 시스템 — dismiss 가능, 큐 관리, 자동 만료.

const TOAST = (() => {
  const stack = document.getElementById("toast-stack");
  const ICONS = { ok: "✓", err: "✕", warn: "!", info: "ⓘ" };

  const show = (message, type = "info", opts = {}) => {
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.setAttribute("role", "alert");
    el.innerHTML = `
      <span class="toast-icon">${ICONS[type] || ICONS.info}</span>
      <div class="toast-body"></div>
      <button class="toast-dismiss" aria-label="닫기" tabindex="0">
        <svg class="icon sm"><use href="#i-x"/></svg>
      </button>
    `;
    el.querySelector(".toast-body").textContent = message;
    const remove = () => {
      if (el.classList.contains("exiting")) return;
      el.classList.add("exiting");
      setTimeout(() => el.remove(), 300);
    };
    el.querySelector(".toast-dismiss").onclick = remove;
    stack.appendChild(el);
    if (opts.persistent !== true) {
      setTimeout(remove, opts.duration ?? 4200);
    }
    return remove;
  };

  return {
    ok: (m, o) => show(m, "ok", o),
    err: (m, o) => show(m, "err", o),
    warn: (m, o) => show(m, "warn", o),
    info: (m, o) => show(m, "info", o),
    show,
  };
})();

window.TOAST = TOAST;
