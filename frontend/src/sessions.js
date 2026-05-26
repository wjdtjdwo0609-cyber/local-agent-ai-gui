// 세션 사이드바 — 인라인 생성/이름변경, 키보드 지원

const SESSIONS = (() => {
  const listEl = document.getElementById("session-list");
  const composer = document.getElementById("session-composer");
  const nameInput = document.getElementById("session-name-input");
  const btnCreate = document.getElementById("btn-session-create");
  const btnCancel = document.getElementById("btn-session-cancel");
  const btnNew = document.getElementById("btn-new-session");
  const statusSession = document.getElementById("status-session");

  let sessions = [];
  let current = null;
  let onChangeCb = null;

  const formatTime = (iso) => {
    try {
      const d = new Date(iso + "Z");
      const now = new Date();
      const diff = (now - d) / 1000;
      if (diff < 60) return "방금";
      if (diff < 3600) return `${Math.floor(diff / 60)}분 전`;
      if (diff < 86400) return `${Math.floor(diff / 3600)}시간 전`;
      return d.toLocaleDateString("ko-KR", { month: "short", day: "numeric" });
    } catch {
      return "";
    }
  };

  const render = () => {
    listEl.innerHTML = "";
    sessions.forEach((s) => {
      const li = document.createElement("li");
      li.className = "session-item";
      if (s.id === current) li.classList.add("active");
      li.dataset.id = s.id;
      const teamInfo = window.TEAMS_STORE && TEAMS_STORE.get(s.team_id);
      const teamBadge = teamInfo
        ? teamInfo.agents.map((a) => a.emoji).join("")
        : "";
      li.innerHTML = `
        <div style="flex:1;min-width:0">
          <div class="session-name" title="${escapeAttr(s.name)}">${escapeHtml(s.name)}</div>
          <div class="session-sub">${formatTime(s.updated_at)} · ${s.backend} ${teamBadge ? `· <span title="${escapeAttr(s.team_id || "")}">${teamBadge}</span>` : ""}</div>
        </div>
        <div class="session-actions">
          <button class="rename" aria-label="이름 변경" title="이름 변경">
            <svg class="icon sm"><use href="#i-edit"/></svg>
          </button>
          <button class="delete" aria-label="삭제" title="삭제">
            <svg class="icon sm"><use href="#i-trash"/></svg>
          </button>
        </div>
      `;
      li.addEventListener("click", (e) => {
        if (e.target.closest(".session-actions")) return;
        setCurrent(s.id);
      });
      li.querySelector(".rename").onclick = (e) => {
        e.stopPropagation();
        beginRename(li, s);
      };
      li.querySelector(".delete").onclick = async (e) => {
        e.stopPropagation();
        if (!confirm(`세션 "${s.name}"을(를) 삭제할까요?`)) return;
        try {
          await fetch(`/api/sessions/${s.id}`, { method: "DELETE" });
          TOAST.ok(`"${s.name}" 삭제됨`);
          await refresh();
        } catch {
          TOAST.err("삭제 실패");
        }
      };
      listEl.appendChild(li);
    });
    if (statusSession) {
      const cur = sessions.find((s) => s.id === current);
      statusSession.textContent = cur ? `📁 ${cur.name}` : "—";
    }
  };

  const beginRename = (li, session) => {
    const nameDiv = li.querySelector(".session-name");
    const input = document.createElement("input");
    input.className = "session-rename";
    input.value = session.name;
    nameDiv.replaceWith(input);
    input.focus();
    input.select();

    const commit = async () => {
      const next = input.value.trim();
      if (next && next !== session.name) {
        try {
          await fetch(`/api/sessions/${session.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: next }),
          });
          TOAST.ok("이름 변경됨");
        } catch {
          TOAST.err("변경 실패");
        }
      }
      await refresh();
    };
    input.onblur = commit;
    input.onkeydown = (e) => {
      if (e.key === "Enter") input.blur();
      else if (e.key === "Escape") {
        input.value = session.name;
        input.blur();
      }
    };
  };

  const refresh = async () => {
    try {
      sessions = await fetch("/api/sessions").then((r) => r.json());
    } catch {
      sessions = [];
    }
    if (sessions.length === 0) {
      const created = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: "session1" }),
      }).then((r) => r.json());
      sessions = [created];
    }
    if (!current || !sessions.find((s) => s.id === current)) {
      setCurrent(sessions[0].id, false);
    }
    render();
    return sessions;
  };

  const setCurrent = (id, fire = true) => {
    current = id;
    render();
    if (fire && onChangeCb) onChangeCb(id);
  };

  const getCurrent = () => current;
  const getAll = () => sessions;
  const onChange = (cb) => (onChangeCb = cb);

  // --- 인라인 생성 ---
  const fillTeamSelect = async () => {
    const sel = document.getElementById("session-team-select");
    if (!sel) return;
    const teams = (window.TEAMS_STORE && TEAMS_STORE.list()) || [];
    const list = teams.length ? teams : await (window.TEAMS_STORE ? TEAMS_STORE.refresh() : Promise.resolve([]));
    sel.innerHTML = "";
    for (const t of list) {
      const opt = document.createElement("option");
      opt.value = t.id;
      const agentStr = (t.agents || []).map((a) => a.emoji).join("");
      opt.textContent = `${agentStr} ${t.name}${t.is_builtin ? "" : " (커스텀)"}`;
      opt.title = t.description || "";
      sel.appendChild(opt);
    }
    updateTeamDesc();
    sel.onchange = updateTeamDesc;
  };
  const updateTeamDesc = () => {
    const sel = document.getElementById("session-team-select");
    const descEl = document.getElementById("session-team-desc");
    if (!sel || !descEl) return;
    const t = window.TEAMS_STORE && TEAMS_STORE.get(sel.value);
    descEl.textContent = (t && t.description) || "";
  };

  const openComposer = async () => {
    composer.hidden = false;
    nameInput.value = `session-${new Date().toISOString().slice(5, 10).replace("-", "")}-${String(Date.now() % 1000).padStart(3, "0")}`;
    await fillTeamSelect();
    nameInput.focus();
    nameInput.select();
  };
  const closeComposer = () => {
    composer.hidden = true;
  };
  const createNew = async () => {
    const name = nameInput.value.trim();
    if (!name) {
      TOAST.warn("이름을 입력하세요");
      return;
    }
    const teamSel = document.getElementById("session-team-select");
    const team_id = (teamSel && teamSel.value) || "dev";
    try {
      const sess = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, team_id }),
      }).then((r) => r.json());
      closeComposer();
      await refresh();
      setCurrent(sess.id);
      TOAST.ok(`"${name}" (${team_id}) 생성`);
    } catch {
      TOAST.err("생성 실패");
    }
  };

  btnNew.onclick = openComposer;
  btnCreate.onclick = createNew;
  btnCancel.onclick = closeComposer;
  nameInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      createNew();
    } else if (e.key === "Escape") {
      closeComposer();
    }
  });

  const escapeHtml = (s) =>
    String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const escapeAttr = (s) => escapeHtml(s).replace(/"/g, "&quot;");

  return { refresh, getCurrent, setCurrent, onChange, createNew: openComposer, getAll };
})();

window.SESSIONS = SESSIONS;
