// 팀 에디터 — 설정 모달 "팀 관리" 탭

const TEAM_EDITOR = (() => {
  const listEl = () => document.getElementById("team-list");
  const detailEl = () => document.getElementById("team-detail");

  let currentTeamId = null;

  const refresh = async () => {
    const teams = await (window.TEAMS_STORE ? TEAMS_STORE.refresh() : Promise.resolve([]));
    renderList(teams);
    if (currentTeamId) {
      const still = teams.find((t) => t.id === currentTeamId);
      if (still) renderDetail(still);
      else currentTeamId = null;
    }
  };

  const renderList = (teams) => {
    const el = listEl();
    if (!el) return;
    el.innerHTML = "";
    for (const t of teams) {
      const item = document.createElement("button");
      item.type = "button";
      item.className = `team-item ${t.id === currentTeamId ? "active" : ""}`;
      const emojis = (t.agents || []).map((a) => a.emoji).join("");
      item.innerHTML = `
        <div class="team-item-name">${escapeHtml(t.name)}</div>
        <div class="team-item-meta">${emojis} · ${t.is_builtin ? "번들" : "커스텀"}</div>
      `;
      item.onclick = () => selectTeam(t);
      el.appendChild(item);
    }
    // "새로 만들기" 푸터
    const add = document.createElement("button");
    add.type = "button";
    add.className = "team-item add-new";
    add.innerHTML = `+ 빈 팀 복제 (dev 기반)`;
    add.onclick = () => cloneFrom("dev");
    el.appendChild(add);
  };

  const selectTeam = async (summary) => {
    currentTeamId = summary.id;
    const detail = await TEAMS_STORE.fetchDetail(summary.id);
    renderList(TEAMS_STORE.list());
    if (detail) renderDetail(detail);
  };

  const renderDetail = (team) => {
    const el = detailEl();
    if (!el) return;
    const isBuiltin = team.is_builtin;
    el.innerHTML = `
      <div class="team-detail-head">
        <h3>${escapeHtml(team.name)} <small>${isBuiltin ? "번들" : "커스텀"}</small></h3>
        <div class="team-actions">
          <button class="btn-ghost sm" data-act="clone">복제</button>
          ${isBuiltin ? "" : `<button class="btn-ghost sm" data-act="delete">삭제</button>`}
          <button class="btn-ghost sm" data-act="export">내보내기</button>
        </div>
      </div>
      <label class="team-field">
        <span>팀 ID</span>
        <input type="text" name="id" value="${escapeAttr(team.id)}" ${isBuiltin ? "readonly" : ""} />
      </label>
      <label class="team-field">
        <span>이름</span>
        <input type="text" name="name" value="${escapeAttr(team.name)}" ${isBuiltin ? "readonly" : ""} />
      </label>
      <label class="team-field">
        <span>설명</span>
        <input type="text" name="description" value="${escapeAttr(team.description || "")}" ${isBuiltin ? "readonly" : ""} />
      </label>
      <div class="team-hooks">
        <label><span>시작</span>${renderAgentSelect("start_agent", team.start_agent, team.agents, isBuiltin)}</label>
        <label><span>코드 저장</span>${renderAgentSelect("code_save_agent", team.code_save_agent, team.agents, isBuiltin, true)}</label>
        <label><span>판정</span>${renderAgentSelect("verdict_agent", team.verdict_agent, team.agents, isBuiltin, true)}</label>
        <label><span>재시도</span>${renderAgentSelect("autofix_agent", team.autofix_agent, team.agents, isBuiltin, true)}</label>
      </div>
      <h4>에이전트 4명</h4>
      <div class="team-agents">${team.agents.map((a, i) => renderSlotEditor(a, i, isBuiltin)).join("")}</div>
      ${isBuiltin ? "" : `<div class="row-actions" style="margin-top:16px"><button class="btn-primary sm" data-act="save">저장</button></div>`}
    `;
    bindHandlers(el, team);
  };

  const renderAgentSelect = (name, current, agents, readonly, allowNull = false) => {
    const options = [
      ...(allowNull ? [`<option value="" ${!current ? "selected" : ""}>(없음)</option>`] : []),
      ...agents.map(
        (a) => `<option value="${escapeAttr(a.id)}" ${a.id === current ? "selected" : ""}>${escapeHtml(a.display || a.id)}</option>`,
      ),
    ].join("");
    return `<select name="${name}" ${readonly ? "disabled" : ""}>${options}</select>`;
  };

  const renderSlotEditor = (agent, idx, readonly) => `
    <div class="team-slot" data-idx="${idx}">
      <div class="team-slot-head">
        <input type="text" name="display" value="${escapeAttr(agent.display)}" placeholder="이름" ${readonly ? "readonly" : ""} />
        <input type="text" name="id" value="${escapeAttr(agent.id)}" placeholder="id" ${readonly ? "readonly" : ""} />
        <input type="text" name="emoji" value="${escapeAttr(agent.emoji || "")}" placeholder="🤖" maxlength="4" style="width:52px" ${readonly ? "readonly" : ""} />
        <input type="color" name="color" value="${escapeAttr(agent.color || "#7aa2ff")}" ${readonly ? "disabled" : ""} />
      </div>
      <input type="text" name="role" value="${escapeAttr(agent.role || "")}" placeholder="역할 부제" ${readonly ? "readonly" : ""} />
      <textarea name="prompt" placeholder="시스템 프롬프트" ${readonly ? "readonly" : ""}>${escapeHtml(agent.prompt || "")}</textarea>
      <div class="team-slot-models">
        <label><span>Ollama</span><input type="text" name="model_ollama" value="${escapeAttr((agent.default_model || {}).ollama || "")}" ${readonly ? "readonly" : ""} /></label>
        <label><span>MLX</span><input type="text" name="model_mlx" value="${escapeAttr((agent.default_model || {}).mlx || "")}" ${readonly ? "readonly" : ""} /></label>
      </div>
    </div>
  `;

  const collectTeam = (root) => {
    const get = (name) => root.querySelector(`[name="${name}"]`)?.value ?? "";
    const slots = root.querySelectorAll(".team-slot");
    const agents = [...slots].map((s) => {
      const field = (n) => s.querySelector(`[name="${n}"]`)?.value ?? "";
      return {
        id: field("id").trim(),
        display: field("display").trim(),
        role: field("role").trim(),
        emoji: field("emoji").trim() || "🤖",
        color: field("color"),
        prompt: field("prompt"),
        default_model: {
          ollama: field("model_ollama").trim(),
          mlx: field("model_mlx").trim(),
        },
      };
    });
    const getHook = (name) => {
      const v = get(name);
      return v === "" ? null : v;
    };
    return {
      id: get("id").trim(),
      name: get("name").trim(),
      description: get("description"),
      agents,
      start_agent: get("start_agent"),
      code_save_agent: getHook("code_save_agent"),
      verdict_agent: getHook("verdict_agent"),
      autofix_agent: getHook("autofix_agent"),
    };
  };

  const bindHandlers = (root, team) => {
    root.querySelector('[data-act="clone"]')?.addEventListener("click", () => cloneFrom(team.id));
    root.querySelector('[data-act="delete"]')?.addEventListener("click", async () => {
      if (!confirm(`팀 "${team.name}" 삭제?`)) return;
      await fetch(`/api/teams/${encodeURIComponent(team.id)}`, { method: "DELETE" });
      currentTeamId = null;
      await refresh();
      detailEl().innerHTML = '<p class="hint">삭제됨.</p>';
      TOAST.ok("팀 삭제됨");
    });
    root.querySelector('[data-act="export"]')?.addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(team, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `team-${team.id}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    });
    root.querySelector('[data-act="save"]')?.addEventListener("click", async () => {
      const updated = collectTeam(root);
      try {
        const r = await fetch(`/api/teams/${encodeURIComponent(team.id)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(updated),
        });
        if (!r.ok) {
          const err = await r.json().catch(() => ({}));
          TOAST.err(err.message || "저장 실패");
          return;
        }
        TOAST.ok("팀 저장됨");
        await refresh();
      } catch {
        TOAST.err("저장 실패");
      }
    });
  };

  const cloneFrom = async (sourceId) => {
    const base = await TEAMS_STORE.fetchDetail(sourceId);
    if (!base) {
      TOAST.err("원본 조회 실패");
      return;
    }
    const newId = prompt(
      "새 팀 ID (소문자 영문/숫자/-_ 2자 이상)",
      `${sourceId}-copy`,
    );
    if (!newId) return;
    const r = await fetch("/api/teams", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ from: sourceId, id: newId.trim(), name: `${base.name} (복사)` }),
    });
    if (!r.ok) {
      const err = await r.json().catch(() => ({}));
      TOAST.err(err.message || "복제 실패");
      return;
    }
    const created = await r.json();
    TOAST.ok(`복제: ${created.id}`);
    await refresh();
    await selectTeam(created);
  };

  // 설정 모달 열릴 때 팀 탭 로드
  document.addEventListener("click", (e) => {
    const tab = e.target.closest('.tab[data-tab="tab-teams"]');
    if (tab) refresh();
  });
  const btnSettings = document.getElementById("btn-settings");
  if (btnSettings) {
    btnSettings.addEventListener("click", () => {
      // 이미 teams 탭이 활성이면 갱신
      const active = document.querySelector(".tab.active");
      if (active && active.dataset.tab === "tab-teams") refresh();
    });
  }

  const escapeHtml = (s) =>
    String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const escapeAttr = (s) => escapeHtml(s).replace(/"/g, "&quot;");

  return { refresh, selectTeam, cloneFrom };
})();

window.TEAM_EDITOR = TEAM_EDITOR;
