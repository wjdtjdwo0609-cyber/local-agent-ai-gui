// 최초 사용 코치 마크 + 단축키 맵(⌘?) + ⓘ 툴팁

const COACH = (() => {
  const LS = "localagent.coachSeen";
  const seen = () => localStorage.getItem(LS) === "1";
  const markSeen = () => localStorage.setItem(LS, "1");
  const reset = () => localStorage.removeItem(LS);

  const STEPS = [
    {
      target: "#btn-command",
      title: "빠른 실행",
      body: "⌘K를 누르면 세션 전환·설정·명령을 한 곳에서 검색할 수 있습니다.",
      placement: "bottom",
    },
    {
      target: "#team-graph",
      title: "4명의 에이전트",
      body: "PM이 요청을 받아 Architect→Developer→QA 순으로 자동 인계. 활성 노드가 깜박입니다.",
      placement: "bottom",
    },
    {
      target: "#composer",
      title: "요청 입력",
      body: "⌘+Enter로 전송. 📚 버튼으로 자주 쓰는 프롬프트를 템플릿으로 저장하세요.",
      placement: "top",
    },
    {
      target: "#btn-settings",
      title: "설정",
      body: "백엔드 전환·모델 매핑·커스텀 프롬프트·테마·언어 모두 여기에.",
      placement: "bottom",
    },
    {
      target: "#rightbar",
      title: "결과물 관리",
      body: "Developer가 만든 파일이 여기에 자동 저장됩니다. 행 위 호버 시 다운로드·Finder·VS Code 버튼.",
      placement: "left",
    },
  ];

  let idx = 0;
  let bubbleEl = null;

  const positionBubble = (target, placement) => {
    if (!bubbleEl) return;
    const rect = target.getBoundingClientRect();
    const b = bubbleEl.getBoundingClientRect();
    const margin = 12;
    let top, left;
    if (placement === "bottom") {
      top = rect.bottom + margin;
      left = rect.left + rect.width / 2 - b.width / 2;
    } else if (placement === "top") {
      top = rect.top - b.height - margin;
      left = rect.left + rect.width / 2 - b.width / 2;
    } else if (placement === "left") {
      top = rect.top + rect.height / 2 - b.height / 2;
      left = rect.left - b.width - margin;
    } else {
      top = rect.top;
      left = rect.right + margin;
    }
    top = Math.max(12, Math.min(window.innerHeight - b.height - 12, top));
    left = Math.max(12, Math.min(window.innerWidth - b.width - 12, left));
    bubbleEl.style.top = top + "px";
    bubbleEl.style.left = left + "px";
  };

  const render = () => {
    if (bubbleEl) bubbleEl.remove();
    const step = STEPS[idx];
    if (!step) return done();
    const target = document.querySelector(step.target);
    if (!target) return next();

    target.classList.add("coach-spotlight");
    bubbleEl = document.createElement("div");
    bubbleEl.className = "coach-bubble";
    bubbleEl.innerHTML = `
      <div class="coach-title">${step.title}</div>
      <div class="coach-body">${step.body}</div>
      <div class="coach-foot">
        <span class="coach-step">${idx + 1} / ${STEPS.length}</span>
        <div class="coach-actions">
          <button class="btn-ghost sm coach-skip">건너뛰기</button>
          <button class="btn-primary sm coach-next">${idx === STEPS.length - 1 ? "완료" : "다음"}</button>
        </div>
      </div>
    `;
    document.body.appendChild(bubbleEl);
    bubbleEl.querySelector(".coach-next").onclick = next;
    bubbleEl.querySelector(".coach-skip").onclick = done;
    positionBubble(target, step.placement);
    target.scrollIntoView({ block: "center", inline: "center", behavior: "smooth" });
  };

  const next = () => {
    const prev = STEPS[idx];
    if (prev) {
      const t = document.querySelector(prev.target);
      t?.classList.remove("coach-spotlight");
    }
    idx++;
    render();
  };

  const done = () => {
    STEPS.forEach((s) => {
      const t = document.querySelector(s.target);
      t?.classList.remove("coach-spotlight");
    });
    if (bubbleEl) bubbleEl.remove();
    bubbleEl = null;
    markSeen();
  };

  const start = () => {
    idx = 0;
    render();
  };

  const maybeStart = () => {
    if (seen()) return;
    // Wizard 먼저, 그 후
    const waitWizard = setInterval(() => {
      if (!document.querySelector(".wizard-modal")) {
        clearInterval(waitWizard);
        if (WIZARD.isDone && WIZARD.isDone()) {
          setTimeout(start, 500);
        }
      }
    }, 500);
  };

  document.addEventListener("DOMContentLoaded", maybeStart);

  return { start, done, reset, maybeStart, seen, markSeen };
})();

// 단축키 맵 모달 (⌘?)
const SHORTCUTS_HELP = (() => {
  let modal = null;
  const SHORTCUTS = [
    ["⌘ K", "빠른 실행 팔레트"],
    ["⌘ ⇧ K", "프롬프트 템플릿"],
    ["⌘ N", "새 세션"],
    ["⌘ B", "사이드바 토글"],
    ["⌘ ,", "설정"],
    ["⌘ /", "입력창 포커스"],
    ["⌘ ↵", "전송"],
    ["Esc", "모달 닫기 / 실행 취소"],
    ["⌘ ?", "단축키 목록"],
  ];
  const show = () => {
    if (modal) return;
    modal = document.createElement("div");
    modal.className = "modal";
    modal.setAttribute("role", "dialog");
    modal.innerHTML = `
      <div class="modal-card" style="width:440px">
        <header>
          <h2>⌨️ 단축키</h2>
          <button class="icon-btn" data-close aria-label="닫기"><svg class="icon"><use href="#i-x"/></svg></button>
        </header>
        <div style="padding:14px 18px">
          <div class="sc-list">
            ${SHORTCUTS.map(
              ([k, d]) => `
              <div class="sc-row"><span class="sc-label">${d}</span><kbd>${k}</kbd></div>
            `,
            ).join("")}
          </div>
          <p class="hint" style="margin-top:16px">Windows/Linux에서는 <kbd>⌘</kbd> 대신 <kbd>Ctrl</kbd>.</p>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    modal.querySelector("[data-close]").onclick = close;
    modal.addEventListener("click", (e) => { if (e.target === modal) close(); });
  };
  const close = () => { if (modal) { modal.remove(); modal = null; } };
  const isOpen = () => !!modal;
  return { show, close, isOpen };
})();

window.COACH = COACH;
window.SHORTCUTS_HELP = SHORTCUTS_HELP;
