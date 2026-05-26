// 메인 앱 — WebSocket, 채팅 렌더링, 키보드, 전역 상태

const APP = (() => {
  const chatEl = document.getElementById("chat");
  const emptyEl = document.getElementById("empty-state");
  const inputEl = document.getElementById("input");
  const sendBtn = document.getElementById("btn-send");
  const cancelBtn = document.getElementById("btn-cancel");
  const composer = document.getElementById("composer");
  const charCountEl = document.getElementById("char-count");
  const backendSelect = document.getElementById("backend-select");
  const backendStatus = document.getElementById("backend-status");
  const wsIndicator = document.querySelector("#status-left .ws-indicator");
  const statusWs = document.getElementById("status-ws");
  const statusRun = document.getElementById("status-run");
  const btnToggleSidebar = document.getElementById("btn-toggle-sidebar");
  const appEl = document.getElementById("app");

  let ws = null;
  let reconnectDelay = 800;
  let currentMsg = null; // {agent, el, bodyEl, raw, startedAt}
  let isRunning = false;

  // 팀 주입으로 동적 구성 — 기본은 dev 팀 폴백
  const AGENT = {
    user: { name: "You", role: "", initials: "Y", color: "#8591a3" },
  };
  const applyTeamAgents = (team) => {
    // user는 유지
    for (const k of Object.keys(AGENT)) {
      if (k !== "user") delete AGENT[k];
    }
    if (!team || !team.agents) return;
    for (const a of team.agents) {
      AGENT[a.id] = {
        name: a.display,
        role: a.role || "",
        initials: a.emoji || "🤖",
        color: a.color || "#7aa2ff",
      };
    }
  };
  // 기본값 주입 (hello 이벤트 이전까지 사용)
  applyTeamAgents({
    agents: [
      { id: "pm", display: "PM", role: "Project Manager", emoji: "🧭", color: "#7fc8ff" },
      { id: "architect", display: "Architect", role: "System Architect", emoji: "🏗️", color: "#b084ff" },
      { id: "developer", display: "Developer", role: "Full-Stack Developer", emoji: "💻", color: "#56d364" },
      { id: "qa", display: "QA", role: "Quality Assurance", emoji: "🔍", color: "#f5bf6c" },
    ],
  });

  // --- 채팅 렌더링 ---

  const updateEmpty = () => {
    const hasMessages = chatEl.children.length > 0;
    chatEl.classList.toggle("has-messages", hasMessages);
    emptyEl.hidden = hasMessages;
  };

  // 가상화 보조: 일정 수 초과 시 오래된 메시지 자동 collapse
  const VIRT_VISIBLE_RECENT = 50;
  const maybeCollapseOld = () => {
    const msgs = chatEl.querySelectorAll(".msg");
    if (msgs.length <= VIRT_VISIBLE_RECENT) return;
    const cutoff = msgs.length - VIRT_VISIBLE_RECENT;
    for (let i = 0; i < cutoff; i++) {
      msgs[i].classList.add("collapsed");
    }
  };

  const addMsg = (agent, { raw = "", finalized = false } = {}) => {
    const info = AGENT[agent] || Object.values(AGENT)[1] || AGENT.user;
    const el = document.createElement("div");
    el.className = `msg ${agent}`;
    const avatarStyle = info.color
      ? ` style="background: linear-gradient(135deg, ${info.color}, ${adjustColor(info.color, -20)}); color: ${isLight(info.color) ? "#0a0d13" : "#fff"};"`
      : "";
    el.innerHTML = `
      <div class="msg-avatar"${avatarStyle}>${info.initials}</div>
      <div class="msg-main">
        <div class="msg-head">
          <span class="name">${info.name}</span>
          ${info.role ? `<span class="role">${info.role}</span>` : ""}
          <button class="copy-btn" aria-label="메시지 복사" title="복사">
            <svg class="icon sm"><use href="#i-copy"/></svg>
          </button>
          <span class="time">${new Date().toLocaleTimeString("ko-KR", { hour12: false })}</span>
        </div>
        <div class="msg-body"></div>
      </div>
    `;
    const bodyEl = el.querySelector(".msg-body");
    const msg = { agent, el, bodyEl, raw, startedAt: performance.now() };
    if (raw && finalized) {
      bodyEl.innerHTML = MD.render(raw);
    }
    el.querySelector(".copy-btn").onclick = () => {
      navigator.clipboard.writeText(msg.raw).then(() => TOAST.ok("복사됨"));
    };
    // collapse 확장 버튼
    const expandBtn = document.createElement("button");
    expandBtn.className = "msg-expand";
    expandBtn.textContent = "⇩ 전체 보기";
    expandBtn.onclick = () => el.classList.remove("collapsed");
    el.querySelector(".msg-main").appendChild(expandBtn);

    chatEl.appendChild(el);
    chatEl.scrollTop = chatEl.scrollHeight;
    updateEmpty();
    maybeCollapseOld();
    return msg;
  };

  const appendChunk = (agent, chunk) => {
    if (!currentMsg || currentMsg.agent !== agent) {
      if (currentMsg) finalizeCurrentMsg();
      currentMsg = addMsg(agent);
      currentMsg.el.classList.add("thinking");
    }
    currentMsg.raw += chunk;
    // 스트리밍 중엔 마크다운 1회 렌더 + 커서 붙이기
    currentMsg.bodyEl.innerHTML = MD.render(currentMsg.raw) + `<span class="cursor"></span>`;
    // 맨 아래 근처면 자동 스크롤
    const nearBottom = chatEl.scrollHeight - chatEl.scrollTop - chatEl.clientHeight < 120;
    if (nearBottom) chatEl.scrollTop = chatEl.scrollHeight;
  };

  const finalizeCurrentMsg = () => {
    if (!currentMsg) return;
    currentMsg.bodyEl.innerHTML = MD.render(currentMsg.raw);
    currentMsg.el.classList.remove("thinking");
    currentMsg = null;
  };

  const finalizeMsg = (ev) => {
    if (!currentMsg || currentMsg.agent !== ev.agent) {
      if (currentMsg) finalizeCurrentMsg();
      currentMsg = addMsg(ev.agent, { raw: ev.full_content || "", finalized: true });
    } else {
      currentMsg.raw = ev.full_content || currentMsg.raw;
      currentMsg.bodyEl.innerHTML = MD.render(currentMsg.raw);
    }
    currentMsg.el.classList.remove("thinking");
    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const secs = ((ev.elapsed_ms || 0) / 1000).toFixed(1);
    meta.innerHTML = `
      <span>⇅ ${ev.tokens_in || 0} / ${ev.tokens_out || 0} tok</span>
      <span>⏱ ${secs}s</span>
    `;
    currentMsg.el.querySelector(".msg-main").appendChild(meta);
    currentMsg = null;
  };

  const clearChat = () => {
    chatEl.innerHTML = "";
    currentMsg = null;
    updateEmpty();
  };

  // 모델 로드 준비 중 placeholder (turn_start ~ first chunk)
  const preparingEls = new Map();
  const showPreparing = (agent, model) => {
    if (preparingEls.has(agent)) return;
    const info = AGENT[agent] || AGENT.pm;
    const el = document.createElement("div");
    el.className = `msg ${agent} preparing`;
    el.innerHTML = `
      <div class="msg-avatar">${info.initials}</div>
      <div class="msg-main">
        <div class="msg-head">
          <span class="name">${info.name}</span>
          <span class="role">${info.role}</span>
        </div>
        <div class="msg-body prep-body">
          <span class="prep-icon">🔌</span>
          <span class="prep-text">모델 준비 중</span>
          <span class="prep-model">${escapeHtml(model)}</span>
          <span class="prep-dots"><i></i><i></i><i></i></span>
          <span class="prep-elapsed" data-start="${Date.now()}">0s</span>
        </div>
      </div>
    `;
    chatEl.appendChild(el);
    chatEl.scrollTop = chatEl.scrollHeight;
    // 경과 시간 업데이트
    const elapsedEl = el.querySelector(".prep-elapsed");
    const timer = setInterval(() => {
      if (!elapsedEl.isConnected) return clearInterval(timer);
      const sec = Math.floor((Date.now() - parseInt(elapsedEl.dataset.start, 10)) / 1000);
      elapsedEl.textContent = sec < 60 ? `${sec}s` : `${Math.floor(sec / 60)}m ${sec % 60}s`;
    }, 1000);
    preparingEls.set(agent, { el, timer });
  };
  const clearPreparing = (agent) => {
    const entry = preparingEls.get(agent);
    if (!entry) return;
    clearInterval(entry.timer);
    entry.el.remove();
    preparingEls.delete(agent);
  };
  const clearAllPreparing = () => {
    preparingEls.forEach((entry) => {
      clearInterval(entry.timer);
      entry.el.remove();
    });
    preparingEls.clear();
  };

  const renderHistory = (messages) => {
    clearChat();
    messages.forEach((m) => {
      addMsg(m.agent || m.role || "pm", { raw: m.content || "", finalized: true });
    });
    chatEl.scrollTop = chatEl.scrollHeight;
  };

  // --- 상태 표시 ---

  const setRunning = (running) => {
    isRunning = running;
    sendBtn.hidden = running;
    cancelBtn.hidden = !running;
    sendBtn.disabled = running || !backendOk;
    statusRun.textContent = running ? "⚡ 실행 중" : "대기";
    if (window.TEAM_CHIP) TEAM_CHIP.setRunning(running);
  };

  let backendOk = true;
  const setBackendStatus = (ok, label) => {
    backendOk = ok;
    backendStatus.className = `status-pill ${ok ? "ok" : "err"}`;
    backendStatus.querySelector(".label").textContent = label;
    sendBtn.disabled = isRunning || !ok;
  };

  const setWsStatus = (state, label) => {
    wsIndicator.className = `ws-indicator ${state}`;
    statusWs.textContent = label;
  };

  // --- 이벤트 핸들러 ---

  const handleEvent = (ev) => {
    switch (ev.type) {
      case "hello":
        backendSelect.value = ev.current_backend;
        if (ev.teams) {
          TEAMS_STORE.set(ev.teams);
        }
        refreshBackendStatus();
        break;

      case "run_started":
        setRunning(true);
        NOTIFY.onRunStarted();
        break;

      case "run_finished":
        setRunning(false);
        if (currentMsg) finalizeCurrentMsg();
        clearAllPreparing();
        break;

      case "turn_start":
        GRAPH.setState(ev.agent, "thinking");
        GRAPH.setModel(ev.agent, ev.model);
        if (ev.turn > 1) {
          const prev = GRAPH.ORDER[GRAPH.ORDER.indexOf(ev.agent) - 1];
          if (prev) GRAPH.highlightEdge(prev, ev.agent, true);
        }
        STATS.onTurnStart(ev);
        NOTIFY.onTurnStart(ev);
        showPreparing(ev.agent, ev.model);
        break;

      case "agent_ready":
        clearPreparing(ev.agent);
        break;

      case "message_chunk":
        clearPreparing(ev.agent);
        appendChunk(ev.agent, ev.content);
        break;

      case "message_complete": {
        clearPreparing(ev.agent);
        GRAPH.setState(ev.agent, "done");
        const prev = GRAPH.ORDER[GRAPH.ORDER.indexOf(ev.agent) - 1];
        if (prev) GRAPH.highlightEdge(prev, ev.agent, false);
        finalizeMsg(ev);
        STATS.onMessageComplete(ev);
        break;
      }

      case "file_saved": {
        const banner = document.createElement("div");
        banner.className = "file-saved-banner";
        banner.innerHTML = `💾 <strong>${escapeHtml(ev.relative_path)}</strong>`;
        banner.title = "클릭하면 파일 뷰어";
        banner.onclick = () => FILES.openFile(ev.relative_path);
        chatEl.appendChild(banner);
        FILES.refresh();
        break;
      }

      case "verdict": {
        const banner = document.createElement("div");
        banner.className = `verdict-banner ${ev.result}`;
        banner.innerHTML =
          ev.result === "APPROVED"
            ? `<span>✓</span><span>QA 승인 — 작업 완료</span>`
            : `<span>✕</span><span>QA 거부 — 자동 수정 시도</span>`;
        chatEl.appendChild(banner);
        if (ev.result === "REJECT") {
          GRAPH.setState("qa", "rejected");
          // 사용자 개입 입력창
          const fix = document.createElement("div");
          fix.className = "qa-fix-input";
          fix.innerHTML = `
            <label>↩ 방향 지시 추가 (선택) — 다음 Developer 턴에 반영됩니다</label>
            <textarea placeholder="예: 버튼 색상을 파란색으로 바꿔줘, 에러 처리 강화해줘…"></textarea>
            <div class="qa-fix-actions">
              <button class="btn-ghost sm">건너뛰기</button>
              <button class="btn-primary sm">힌트 전송</button>
            </div>
          `;
          const ta = fix.querySelector("textarea");
          const [skipBtn, sendBtn] = fix.querySelectorAll("button");
          skipBtn.onclick = () => fix.remove();
          sendBtn.onclick = () => {
            const hint = ta.value.trim();
            if (hint) send({ type: "user_fix_hint", hint });
            fix.remove();
          };
          chatEl.appendChild(fix);
        }
        NOTIFY.onVerdict(ev.result);
        break;
      }

      case "auto_fix":
        TOAST.warn(`자동 수정 ${ev.count}/${ev.max}`, { duration: 2400 });
        GRAPH.setState("developer", "thinking");
        NOTIFY.onAutoFix();
        break;

      case "verdict_required":
        ERROR_PANEL.renderVerdictRequired(ev);
        TOAST.warn("판정 입력이 필요합니다", { duration: 4000 });
        break;

      case "awaiting_user_hint":
        // REJECT 후 2초간 힌트 대기 중 — 시각 피드백
        TOAST.info
          ? TOAST.info("⏳ 피드백 대기 중 (2초 내 입력 가능)", { duration: 1800 })
          : TOAST.warn("⏳ 피드백 대기 중");
        break;

      case "work_complete": {
        const map = {
          approved: ["✅ 작업 완료", "ok"],
          rejected: ["❌ QA 거부 최종", "err"],
          max_turns: ["⚠️ 최대 턴 도달", "warn"],
          max_fixes: ["⚠️ 자동 수정 한계 도달", "warn"],
          cancelled: ["🛑 사용자 취소", "warn"],
        };
        const [msg, type] = map[ev.status] || [ev.status, "info"];
        TOAST[type] ? TOAST[type](msg) : TOAST.show(msg);
        NOTIFY.onWorkComplete(ev.status);
        break;
      }

      case "error":
        if (ev.hints && ev.hints.length) {
          ERROR_PANEL.render(ev.message, ev.hints);
        } else {
          TOAST.err(ev.message);
        }
        setRunning(false);
        clearAllPreparing();
        NOTIFY.onError(ev.message);
        break;

      case "backend_switched":
        if (ev.ok) {
          backendSelect.value = ev.backend;
          TOAST.ok(`백엔드 → ${ev.backend}`);
        } else {
          TOAST.err(`백엔드 전환 실패: ${ev.message}`, { duration: 8000 });
        }
        refreshBackendStatus();
        break;

      case "prompt_updated":
        TOAST.ok(`프롬프트 저장: ${ev.agent}`);
        break;

      case "model_updated":
        TOAST.ok(`모델: ${ev.agent} → ${ev.model}`);
        break;

      case "session_created":
        SESSIONS.refresh().then(() => SESSIONS.setCurrent(ev.session.id));
        break;

      case "pong":
      case "ack":
        break;
    }
  };

  // --- WebSocket ---

  const connect = () => {
    setWsStatus("", "연결 중");
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${proto}//${location.host}/ws`);
    ws.onopen = () => {
      reconnectDelay = 800;
      setWsStatus("ok", "연결됨");
    };
    ws.onmessage = (ev) => {
      try {
        handleEvent(JSON.parse(ev.data));
      } catch (e) {
        console.error("bad frame", e, ev.data);
      }
    };
    ws.onclose = () => {
      setWsStatus("err", "끊김 · 재연결 중");
      setBackendStatus(false, "연결 끊김");
      setRunning(false);
      setTimeout(connect, reconnectDelay);
      reconnectDelay = Math.min(reconnectDelay * 1.5, 10000);
    };
    ws.onerror = () => {};
  };

  const send = (data) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(data));
      return true;
    }
    TOAST.err("WebSocket 연결 안됨");
    return false;
  };

  const refreshBackendStatus = async () => {
    try {
      const data = await fetch("/api/backends/status").then((r) => r.json());
      const cur = data.backends[data.current];
      if (cur && cur.ok) setBackendStatus(true, `${data.current} OK`);
      else setBackendStatus(false, `${data.current} 문제`);
    } catch {
      setBackendStatus(false, "상태 확인 실패");
    }
  };

  // --- 세션 전환 ---

  SESSIONS.onChange(async (sid) => {
    // 세션 팀 메타 조회 → 그래프/AGENT 팀에 맞게 재구성
    try {
      const sessList = await fetch("/api/sessions").then((r) => r.json());
      const sess = sessList.find((s) => s.id === sid);
      const teamId = (sess && sess.team_id) || "dev";
      const teamDetail = await TEAMS_STORE.fetchDetail(teamId);
      if (teamDetail) {
        applyTeamAgents(teamDetail);
        GRAPH.setTeam(teamDetail);
        if (window.TEAM_CHIP) TEAM_CHIP.setTeam(teamDetail);
      }
    } catch {}

    try {
      const msgs = await fetch(`/api/sessions/${sid}/messages`).then((r) => r.json());
      renderHistory(msgs);
    } catch {
      clearChat();
    }
    FILES.setSession(sid);
    STATS.loadFromServer(sid);
    GRAPH.reset();
  });

  // --- 입력/전송 ---

  const autoGrow = () => {
    inputEl.style.height = "auto";
    inputEl.style.height = Math.min(200, inputEl.scrollHeight) + "px";
  };

  const updateCharCount = () => {
    charCountEl.textContent = inputEl.value.length.toLocaleString();
  };

  const handleSubmit = (ev) => {
    if (ev) ev.preventDefault();
    if (isRunning) return;
    const text = inputEl.value.trim();
    if (!text) return;
    const sid = SESSIONS.getCurrent();
    if (!sid) {
      TOAST.err("세션이 없습니다");
      return;
    }
    addMsg("user", { raw: text, finalized: true });
    inputEl.value = "";
    autoGrow();
    updateCharCount();
    GRAPH.reset();
    STATS.reset();
    send({ type: "user_input", text, session_id: sid });
  };

  const handleCancel = () => {
    if (!isRunning) return;
    send({ type: "cancel_run" });
    TOAST.warn("중단 요청 전송");
  };

  composer.addEventListener("submit", handleSubmit);
  cancelBtn.addEventListener("click", handleCancel);
  inputEl.addEventListener("input", () => {
    autoGrow();
    updateCharCount();
  });
  inputEl.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      handleSubmit(e);
    }
  });

  // 예제 프롬프트 칩
  document.querySelectorAll(".chip[data-prompt]").forEach((chip) => {
    chip.onclick = () => {
      inputEl.value = chip.dataset.prompt;
      autoGrow();
      updateCharCount();
      inputEl.focus();
    };
  });

  // 템플릿 팝오버 버튼
  const btnTemplates = document.getElementById("btn-templates");
  if (btnTemplates) {
    btnTemplates.onclick = () => TEMPLATES.openPopover();
  }

  // 백엔드 전환
  backendSelect.addEventListener("change", () => {
    send({ type: "switch_backend", backend: backendSelect.value });
  });

  // 사이드바 토글 (데스크톱) + 드로어 (모바일)
  const sidebarCollapsedKey = "localagent.sidebarCollapsed";
  if (localStorage.getItem(sidebarCollapsedKey) === "1") {
    appEl.classList.add("sidebar-collapsed");
  }
  const isMobile = () => window.matchMedia("(max-width: 820px)").matches;
  const isTabletOrSmaller = () => window.matchMedia("(max-width: 1100px)").matches;

  btnToggleSidebar.onclick = () => {
    if (isMobile()) {
      appEl.classList.toggle("sidebar-open");
      appEl.classList.remove("rightbar-open");
    } else {
      const collapsed = appEl.classList.toggle("sidebar-collapsed");
      localStorage.setItem(sidebarCollapsedKey, collapsed ? "1" : "0");
    }
  };

  const btnToggleRightbar = document.getElementById("btn-toggle-rightbar");
  if (btnToggleRightbar) {
    btnToggleRightbar.onclick = () => {
      if (!isTabletOrSmaller()) return;
      appEl.classList.toggle("rightbar-open");
      appEl.classList.remove("sidebar-open");
    };
  }

  // 드로어 backdrop 클릭 시 닫기
  document.addEventListener("click", (e) => {
    if (!isTabletOrSmaller()) return;
    const sb = document.getElementById("sidebar");
    const rb = document.getElementById("rightbar");
    const topbar = document.getElementById("topbar");
    if (
      appEl.classList.contains("sidebar-open") &&
      !sb.contains(e.target) &&
      !topbar.contains(e.target)
    ) {
      appEl.classList.remove("sidebar-open");
    }
    if (
      appEl.classList.contains("rightbar-open") &&
      !rb.contains(e.target) &&
      !topbar.contains(e.target)
    ) {
      appEl.classList.remove("rightbar-open");
    }
  });

  // --- 글로벌 키보드 단축키 ---

  const isTyping = (el) => {
    if (!el) return false;
    const tag = el.tagName;
    return tag === "INPUT" || tag === "TEXTAREA" || el.isContentEditable;
  };

  document.addEventListener("keydown", (e) => {
    const mod = e.metaKey || e.ctrlKey;

    if (mod && e.shiftKey && e.key.toLowerCase() === "k") {
      e.preventDefault();
      TEMPLATES.openPopover();
      return;
    }
    if (mod && e.key.toLowerCase() === "k") {
      e.preventDefault();
      COMMANDS.show();
      return;
    }
    if (mod && e.key.toLowerCase() === "n") {
      e.preventDefault();
      document.getElementById("btn-new-session").click();
      return;
    }
    if (mod && e.key.toLowerCase() === "b") {
      e.preventDefault();
      btnToggleSidebar.click();
      return;
    }
    if (mod && e.key === ",") {
      e.preventDefault();
      SETTINGS.show();
      return;
    }
    if (mod && e.key === "/") {
      e.preventDefault();
      inputEl.focus();
      return;
    }
    if (mod && e.key.toLowerCase() === "f") {
      e.preventDefault();
      SEARCH.open();
      return;
    }
    if (mod && (e.key === "?" || (e.shiftKey && e.key === "/"))) {
      e.preventDefault();
      SHORTCUTS_HELP.show();
      return;
    }
    if (e.key === "Escape") {
      if (SHORTCUTS_HELP.isOpen()) {
        SHORTCUTS_HELP.close();
      } else if (COMMANDS.isOpen()) {
        COMMANDS.hide();
      } else if (SETTINGS.isOpen()) {
        SETTINGS.hide();
      } else if (FILES.isModalOpen && FILES.isModalOpen()) {
        FILES.closeModal();
      } else if (isRunning) {
        handleCancel();
      }
      return;
    }
  });

  const escapeHtml = (s) =>
    String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  // 색상 유틸 — 팀 프리셋의 컬러로 아바타 그라데이션 만들 때 사용
  const adjustColor = (hex, pct) => {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex);
    if (!m) return hex;
    const n = parseInt(m[1], 16);
    const r = Math.max(0, Math.min(255, ((n >> 16) & 0xff) + pct));
    const g = Math.max(0, Math.min(255, ((n >> 8) & 0xff) + pct));
    const b = Math.max(0, Math.min(255, (n & 0xff) + pct));
    return "#" + ((r << 16) | (g << 8) | b).toString(16).padStart(6, "0");
  };
  const isLight = (hex) => {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex);
    if (!m) return false;
    const n = parseInt(m[1], 16);
    const r = (n >> 16) & 0xff;
    const g = (n >> 8) & 0xff;
    const b = n & 0xff;
    // 상대 밝기 (perceived)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.6;
  };

  // --- 초기화 ---

  // 팀 칩에서 다른 팀 선택했을 때 — 현재 세션 PATCH 후 UI 즉시 갱신
  if (window.TEAM_CHIP) {
    TEAM_CHIP.onChange(async (newTeam) => {
      const sid = SESSIONS.getCurrent();
      if (!sid) return;
      const r = await fetch(`/api/sessions/${sid}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ team_id: newTeam.id }),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => ({}));
        throw new Error(err.message || "PATCH 실패");
      }
      applyTeamAgents(newTeam);
      GRAPH.setTeam(newTeam);
      // 세션 사이드바도 갱신 (배지 동기화)
      await SESSIONS.refresh();
    });
  }

  const init = async () => {
    // 팀 목록 먼저 로드해야 세션 라벨이 팀 이모지 뱃지를 표시함
    if (window.TEAMS_STORE) {
      try { await TEAMS_STORE.refresh(); } catch {}
    }
    await SESSIONS.refresh();
    const sid = SESSIONS.getCurrent();
    if (sid) {
      try {
        const sessList = await fetch("/api/sessions").then((r) => r.json());
        const sess = sessList.find((s) => s.id === sid);
        const teamId = (sess && sess.team_id) || "dev";
        const teamDetail = await TEAMS_STORE.fetchDetail(teamId);
        if (teamDetail) {
          applyTeamAgents(teamDetail);
          GRAPH.setTeam(teamDetail);
          if (window.TEAM_CHIP) TEAM_CHIP.setTeam(teamDetail);
        }
      } catch {}
      try {
        const msgs = await fetch(`/api/sessions/${sid}/messages`).then((r) => r.json());
        renderHistory(msgs);
      } catch {}
      FILES.setSession(sid);
      STATS.loadFromServer(sid);
    }
    updateEmpty();
    autoGrow();
    updateCharCount();
    connect();
  };

  init();

  return { send, refreshBackendStatus };
})();

window.APP = APP;
