// 프롬프트 템플릿 라이브러리 — 저장/사용/즐겨찾기

const TEMPLATES = (() => {
  const inputEl = () => document.getElementById("input");
  let templates = [];
  let popoverEl = null;

  const load = async () => {
    try {
      templates = await fetch("/api/templates").then((r) => r.json());
    } catch {
      templates = [];
    }
    return templates;
  };

  const openPopover = async () => {
    if (popoverEl) closePopover();
    await load();
    popoverEl = document.createElement("div");
    popoverEl.className = "tpl-popover";
    popoverEl.innerHTML = `
      <div class="tpl-head">
        <input type="text" id="tpl-search" placeholder="템플릿 검색…" />
        <button class="btn-primary sm" id="tpl-save-current">현재 입력 저장</button>
      </div>
      <ul class="tpl-list"></ul>
    `;
    document.body.appendChild(popoverEl);

    // 포지션
    const anchor = document.getElementById("btn-templates");
    const rect = anchor.getBoundingClientRect();
    popoverEl.style.top = rect.top - 8 + "px";
    popoverEl.style.right = window.innerWidth - rect.right + "px";
    popoverEl.style.transform = "translateY(-100%)";

    document.getElementById("tpl-search").addEventListener("input", (e) => {
      render(e.target.value);
    });
    document.getElementById("tpl-save-current").onclick = saveCurrent;

    render("");
    setTimeout(() => document.getElementById("tpl-search").focus(), 30);
    document.addEventListener("click", onOutsideClick, { capture: true });
    document.addEventListener("keydown", onEsc);
  };
  const closePopover = () => {
    if (!popoverEl) return;
    popoverEl.remove();
    popoverEl = null;
    document.removeEventListener("click", onOutsideClick, { capture: true });
    document.removeEventListener("keydown", onEsc);
  };
  const onOutsideClick = (e) => {
    if (popoverEl && !popoverEl.contains(e.target) && !e.target.closest("#btn-templates")) {
      closePopover();
    }
  };
  const onEsc = (e) => {
    if (e.key === "Escape") closePopover();
  };

  const render = (q) => {
    if (!popoverEl) return;
    const needle = q.trim().toLowerCase();
    const filtered = needle
      ? templates.filter(
          (t) => (t.title + " " + t.body + " " + (t.tags || "")).toLowerCase().includes(needle),
        )
      : templates;
    const ul = popoverEl.querySelector(".tpl-list");
    ul.innerHTML = "";
    if (!filtered.length) {
      ul.innerHTML = `<li class="tpl-empty">저장된 템플릿이 없습니다.<br><small>자주 쓰는 요청을 "현재 입력 저장"으로 보관하세요.</small></li>`;
      return;
    }
    filtered.forEach((t) => {
      const li = document.createElement("li");
      li.className = "tpl-item";
      li.innerHTML = `
        <div class="tpl-row">
          <button class="tpl-pin ${t.pinned ? "active" : ""}" title="고정" data-id="${t.id}">${t.pinned ? "★" : "☆"}</button>
          <div class="tpl-body">
            <div class="tpl-title">${escapeHtml(t.title)}</div>
            <div class="tpl-preview">${escapeHtml(t.body.slice(0, 80))}${t.body.length > 80 ? "…" : ""}</div>
          </div>
          <span class="tpl-used">${t.used_count || 0}회</span>
          <button class="tpl-del" title="삭제" data-id="${t.id}">🗑</button>
        </div>
      `;
      li.querySelector(".tpl-body").onclick = () => use(t);
      li.querySelector(".tpl-pin").onclick = (e) => {
        e.stopPropagation();
        togglePin(t);
      };
      li.querySelector(".tpl-del").onclick = (e) => {
        e.stopPropagation();
        remove(t);
      };
      ul.appendChild(li);
    });
  };

  const use = async (t) => {
    const input = inputEl();
    input.value = t.body;
    input.dispatchEvent(new Event("input"));
    input.focus();
    closePopover();
    try {
      await fetch(`/api/templates/${t.id}/use`, { method: "POST" });
    } catch {}
  };

  const saveCurrent = async () => {
    const body = inputEl().value.trim();
    if (!body) {
      TOAST.warn("입력창이 비어있습니다");
      return;
    }
    const title = prompt("템플릿 이름", body.slice(0, 40));
    if (!title) return;
    try {
      const created = await fetch("/api/templates", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, body }),
      }).then((r) => r.json());
      TOAST.ok(`템플릿 저장: ${created.title}`);
      await load();
      render(document.getElementById("tpl-search")?.value || "");
    } catch {
      TOAST.err("저장 실패");
    }
  };

  const togglePin = async (t) => {
    try {
      await fetch(`/api/templates/${t.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pinned: !t.pinned }),
      });
      await load();
      render(document.getElementById("tpl-search")?.value || "");
    } catch {
      TOAST.err("변경 실패");
    }
  };

  const remove = async (t) => {
    if (!confirm(`"${t.title}" 삭제?`)) return;
    try {
      await fetch(`/api/templates/${t.id}`, { method: "DELETE" });
      await load();
      render(document.getElementById("tpl-search")?.value || "");
    } catch {
      TOAST.err("삭제 실패");
    }
  };

  const escapeHtml = (s) =>
    String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  return { openPopover, closePopover, saveCurrent, load };
})();

window.TEMPLATES = TEMPLATES;
