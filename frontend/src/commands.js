// Cmd+K 커맨드 팔레트 — 명령/세션 검색

const COMMANDS = (() => {
  const modal = document.getElementById("command-palette");
  const input = document.getElementById("palette-query");
  const results = document.getElementById("palette-results");
  const btn = document.getElementById("btn-command");

  let items = [];
  let filtered = [];
  let focusedIdx = 0;

  const icon = (name) =>
    `<svg class="icon"><use href="#${name}"/></svg>`;

  const buildItems = () => {
    const sessions = (SESSIONS.getAll ? SESSIONS.getAll() : []).map((s) => ({
      id: `sess-${s.id}`,
      title: s.name,
      subtitle: `세션 · ${s.backend}`,
      icon: "i-folder",
      action: () => SESSIONS.setCurrent(s.id),
    }));

    const commands = [
      {
        id: "cmd-new",
        title: "새 세션 만들기",
        subtitle: "현재 백엔드로 새 세션을 생성",
        icon: "i-plus",
        shortcut: "⌘N",
        action: () => {
          document.getElementById("btn-new-session").click();
        },
      },
      {
        id: "cmd-settings",
        title: "설정 열기",
        subtitle: "모델 매핑 · 프롬프트 · 백엔드",
        icon: "i-settings",
        shortcut: "⌘,",
        action: () => SETTINGS.show(),
      },
      {
        id: "cmd-sidebar",
        title: "사이드바 토글",
        subtitle: "왼쪽 패널 접기/펼치기",
        icon: "i-sidebar",
        shortcut: "⌘B",
        action: () => document.getElementById("btn-toggle-sidebar").click(),
      },
      {
        id: "cmd-backend-ollama",
        title: "백엔드 → Ollama",
        subtitle: "🦙 Ollama HTTP 스트리밍",
        icon: "i-command",
        action: () => {
          document.getElementById("backend-select").value = "ollama";
          document.getElementById("backend-select").dispatchEvent(new Event("change"));
        },
      },
      {
        id: "cmd-backend-mlx",
        title: "백엔드 → MLX",
        subtitle: "🍎 Apple Silicon 네이티브",
        icon: "i-command",
        action: () => {
          document.getElementById("backend-select").value = "mlx";
          document.getElementById("backend-select").dispatchEvent(new Event("change"));
        },
      },
      {
        id: "cmd-cancel",
        title: "현재 실행 중단",
        subtitle: "에이전트 루프 취소",
        icon: "i-stop",
        shortcut: "Esc",
        action: () => {
          const btn = document.getElementById("btn-cancel");
          if (btn && !btn.hidden) btn.click();
        },
      },
    ];

    return [...commands, ...sessions];
  };

  const render = () => {
    results.innerHTML = "";
    if (filtered.length === 0) {
      results.innerHTML = `<li class="palette-empty">결과 없음</li>`;
      return;
    }
    filtered.forEach((item, idx) => {
      const li = document.createElement("li");
      li.className = idx === focusedIdx ? "focused" : "";
      li.setAttribute("role", "option");
      li.innerHTML = `
        ${icon(item.icon)}
        <div style="flex:1;min-width:0">
          <div class="title">${escapeHtml(item.title)}</div>
          <div class="subtitle">${escapeHtml(item.subtitle || "")}</div>
        </div>
        ${item.shortcut ? `<kbd class="shortcut">${item.shortcut}</kbd>` : ""}
      `;
      li.onmouseenter = () => {
        focusedIdx = idx;
        render();
      };
      li.onclick = () => run(item);
      results.appendChild(li);
    });
  };

  const filter = (q) => {
    const needle = q.trim().toLowerCase();
    if (!needle) {
      filtered = items;
    } else {
      filtered = items.filter((it) =>
        (it.title + " " + (it.subtitle || "")).toLowerCase().includes(needle)
      );
    }
    focusedIdx = 0;
    render();
  };

  const run = (item) => {
    hide();
    try {
      item.action();
    } catch (e) {
      console.error(e);
      TOAST.err("실행 실패");
    }
  };

  const show = () => {
    items = buildItems();
    filtered = items;
    focusedIdx = 0;
    input.value = "";
    modal.hidden = false;
    render();
    setTimeout(() => input.focus(), 30);
  };
  const hide = () => {
    modal.hidden = true;
  };
  const isOpen = () => !modal.hidden;

  if (btn) btn.onclick = show;
  modal.addEventListener("click", (e) => {
    if (e.target === modal) hide();
  });
  input.addEventListener("input", () => filter(input.value));
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      hide();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      focusedIdx = Math.min(filtered.length - 1, focusedIdx + 1);
      render();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      focusedIdx = Math.max(0, focusedIdx - 1);
      render();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (filtered[focusedIdx]) run(filtered[focusedIdx]);
    }
  });

  const escapeHtml = (s) =>
    String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  return { show, hide, isOpen };
})();

window.COMMANDS = COMMANDS;
