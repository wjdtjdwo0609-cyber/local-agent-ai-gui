// 그래프 상단 팀 칩 — 현재 세션의 팀 표시 + 클릭 시 변경 팝오버

const TEAM_CHIP = (() => {
  const chipEl = document.getElementById("team-chip");
  const emojisEl = chipEl?.querySelector(".team-chip-emojis");
  const nameEl = chipEl?.querySelector(".team-chip-name");
  const descEl = document.getElementById("team-chip-desc");

  let currentTeam = null; // 현재 표시 중인 팀 detail
  let popoverEl = null;
  let isRunning = false;
  let onChangeCb = null; // (teamDetail) => Promise

  const setTeam = (team) => {
    currentTeam = team;
    if (!team || !emojisEl || !nameEl) return;
    emojisEl.textContent = (team.agents || []).map((a) => a.emoji).join("");
    nameEl.textContent = team.name || team.id;
    if (descEl) descEl.textContent = team.description || "";
  };

  const setRunning = (running) => {
    isRunning = running;
    if (chipEl) {
      chipEl.disabled = running;
      chipEl.title = running ? "실행 중에는 팀 변경 불가" : "팀 변경";
    }
  };

  const onChange = (cb) => {
    onChangeCb = cb;
  };

  // --- 팝오버 ---

  const open = async () => {
    if (isRunning) {
      window.TOAST?.warn("실행 중에는 팀 변경 불가 — 완료 후 다시 시도");
      return;
    }
    close();
    const teams = await (window.TEAMS_STORE
      ? TEAMS_STORE.refresh()
      : Promise.resolve([]));
    if (!teams.length) return;

    popoverEl = document.createElement("div");
    popoverEl.className = "team-chip-popover";
    popoverEl.setAttribute("role", "listbox");
    popoverEl.innerHTML = `
      <div class="tcp-head">팀 전환</div>
      <ul class="tcp-list">
        ${teams
          .map(
            (t) => `
          <li class="tcp-item ${currentTeam && t.id === currentTeam.id ? "current" : ""}"
              role="option"
              data-id="${escapeAttr(t.id)}"
              tabindex="0">
            <div class="tcp-emojis">${(t.agents || []).map((a) => a.emoji).join("")}</div>
            <div class="tcp-body">
              <div class="tcp-name">${escapeHtml(t.name)}${t.is_builtin ? "" : " <small>커스텀</small>"}</div>
              <div class="tcp-desc">${escapeHtml(t.description || "")}</div>
            </div>
            ${currentTeam && t.id === currentTeam.id ? '<span class="tcp-current">●</span>' : ""}
          </li>
        `,
          )
          .join("")}
      </ul>
    `;
    document.body.appendChild(popoverEl);

    // 위치 — 칩 아래
    const rect = chipEl.getBoundingClientRect();
    popoverEl.style.top = rect.bottom + 8 + "px";
    popoverEl.style.left = rect.left + "px";

    chipEl.setAttribute("aria-expanded", "true");

    popoverEl.querySelectorAll(".tcp-item").forEach((li) => {
      li.addEventListener("click", () => choose(li.dataset.id));
      li.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          choose(li.dataset.id);
        }
      });
    });

    setTimeout(() => {
      document.addEventListener("click", onOutside, { capture: true });
      document.addEventListener("keydown", onEsc);
    }, 0);
  };

  const close = () => {
    if (popoverEl) {
      popoverEl.remove();
      popoverEl = null;
    }
    if (chipEl) chipEl.setAttribute("aria-expanded", "false");
    document.removeEventListener("click", onOutside, { capture: true });
    document.removeEventListener("keydown", onEsc);
  };

  const onOutside = (e) => {
    if (popoverEl && !popoverEl.contains(e.target) && !chipEl.contains(e.target)) {
      close();
    }
  };
  const onEsc = (e) => {
    if (e.key === "Escape") close();
  };

  const choose = async (teamId) => {
    close();
    if (currentTeam && teamId === currentTeam.id) return;
    if (!onChangeCb) return;
    try {
      const detail = await TEAMS_STORE.fetchDetail(teamId);
      if (!detail) {
        window.TOAST?.err("팀 정보 조회 실패");
        return;
      }
      await onChangeCb(detail);
      setTeam(detail);
      window.TOAST?.ok(`팀 → ${detail.name}`);
    } catch (e) {
      window.TOAST?.err(`전환 실패: ${e}`);
    }
  };

  if (chipEl) chipEl.addEventListener("click", open);

  const escapeHtml = (s) =>
    String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const escapeAttr = (s) => escapeHtml(s).replace(/"/g, "&quot;");

  return { setTeam, setRunning, onChange, open, close };
})();

window.TEAM_CHIP = TEAM_CHIP;
