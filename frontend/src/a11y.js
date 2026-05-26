// 모달 포커스 트랩 + 모달 열기 시 포커스 저장/복원

const A11Y = (() => {
  const FOCUSABLE = [
    "a[href]",
    "button:not([disabled])",
    "input:not([disabled])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "[tabindex]:not([tabindex='-1'])",
  ].join(",");

  const trapStack = []; // {el, previousActive, handler}

  const focusables = (root) => [...root.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null);

  const activate = (modalEl) => {
    if (!modalEl || trapStack.some((t) => t.el === modalEl)) return;
    const previousActive = document.activeElement;
    const handler = (e) => {
      if (e.key !== "Tab") return;
      const items = focusables(modalEl);
      if (items.length === 0) {
        e.preventDefault();
        modalEl.focus();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    modalEl.addEventListener("keydown", handler);
    trapStack.push({ el: modalEl, previousActive, handler });

    // 초기 포커스
    const auto = modalEl.querySelector("[autofocus], [data-autofocus]");
    (auto || focusables(modalEl)[0] || modalEl).focus?.();
  };

  const deactivate = (modalEl) => {
    const idx = trapStack.findIndex((t) => t.el === modalEl);
    if (idx === -1) return;
    const entry = trapStack[idx];
    modalEl.removeEventListener("keydown", entry.handler);
    trapStack.splice(idx, 1);
    try {
      entry.previousActive?.focus?.();
    } catch {}
  };

  // MutationObserver로 모달 hidden 속성 변화 감시 → 자동 bind
  const watch = (modalEl) => {
    if (!modalEl || modalEl.dataset.a11yWatched === "1") return;
    modalEl.dataset.a11yWatched = "1";
    if (!modalEl.hasAttribute("tabindex")) modalEl.setAttribute("tabindex", "-1");
    modalEl.setAttribute("role", "dialog");
    modalEl.setAttribute("aria-modal", "true");
    new MutationObserver(() => {
      if (modalEl.hidden) deactivate(modalEl);
      else activate(modalEl);
    }).observe(modalEl, { attributes: true, attributeFilter: ["hidden"] });
    if (!modalEl.hidden) activate(modalEl);
  };

  const init = () => {
    document.querySelectorAll(".modal, .palette-card").forEach((el) => {
      if (el.classList.contains("palette-card")) {
        const parent = el.closest(".modal");
        if (parent) watch(parent);
      } else {
        watch(el);
      }
    });
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  return { init, activate, deactivate };
})();

window.A11Y = A11Y;
