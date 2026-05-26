// 에러/판정 필요 패널 — message + hints[] + 선택적 응답 발췌 표시 + 액션 버튼

const ERROR_PANEL = (() => {
  const render = (payload) => {
    const chatEl = document.getElementById("chat");
    const card = document.createElement("div");
    const isVerdictReq = payload._verdict_required === true;
    card.className = `error-panel ${isVerdictReq ? "verdict-required" : ""}`;

    const message = payload.message || "오류가 발생했습니다.";
    const hints = payload.hints || [];
    const responseTail = payload.response_tail;
    const responseLen = payload.response_length;

    const hintsHtml = hints
      .map((h, i) => {
        const actionHtml =
          h.category === "action"
            ? `<button class="hint-action" data-action="${h.action || ""}">${h.title?.split(" ")[0] || "실행"}</button>`
            : h.command
              ? `<div class="hint-cmd">
                  <code>${escapeHtml(h.command)}</code>
                  <button class="hint-copy" data-cmd="${escapeAttr(h.command)}">복사</button>
                </div>`
              : "";
        return `
          <div class="hint" data-idx="${i}">
            <div class="hint-title">${escapeHtml(h.title || "")}</div>
            ${h.description ? `<div class="hint-desc">${escapeHtml(h.description)}</div>` : ""}
            ${actionHtml}
          </div>
        `;
      })
      .join("");

    const tailHtml = responseTail
      ? `<details class="err-response-detail">
          <summary>📄 응답 마지막 ${responseTail.length}자 보기${
            responseLen && responseLen > responseTail.length
              ? ` (전체 ${responseLen}자 중)`
              : ""
          }</summary>
          <pre class="err-response-tail">${escapeHtml(responseTail)}</pre>
        </details>`
      : "";

    const hintInputHtml = isVerdictReq
      ? `<div class="vr-hint-row">
          <label>↩ "다시 시도" 선택 시 추가 지시 (선택)</label>
          <textarea class="vr-hint" placeholder="예: 이번엔 에러 처리 강화해줘"></textarea>
        </div>`
      : "";

    card.innerHTML = `
      <div class="error-panel-head">
        <span class="err-icon">${isVerdictReq ? "🤔" : "⚠️"}</span>
        <div class="err-body">
          <div class="err-title">${isVerdictReq ? "판정 필요" : "오류"}</div>
          <div class="err-msg">${escapeHtml(message)}</div>
          ${tailHtml}
        </div>
        <button class="err-dismiss" aria-label="닫기">✕</button>
      </div>
      ${hintInputHtml}
      ${hints.length ? `<div class="error-panel-hints">${hintsHtml}</div>` : ""}
      ${isVerdictReq ? `<div class="vr-countdown">⏳ <span class="vr-secs">30</span>초 후 자동 거부</div>` : ""}
    `;

    card.querySelector(".err-dismiss").onclick = () => card.remove();
    card.querySelectorAll(".hint-copy").forEach((b) => {
      b.onclick = async () => {
        await navigator.clipboard.writeText(b.dataset.cmd);
        b.textContent = "✓ 복사됨";
        setTimeout(() => (b.textContent = "복사"), 1400);
      };
    });
    card.querySelectorAll(".hint-action").forEach((b) => {
      b.onclick = () => handleAction(b.dataset.action, card);
    });

    if (isVerdictReq) {
      let secs = 30;
      const secsEl = card.querySelector(".vr-secs");
      const timer = setInterval(() => {
        secs -= 1;
        if (secsEl) secsEl.textContent = String(Math.max(0, secs));
        if (secs <= 0) clearInterval(timer);
      }, 1000);
      // 카드 삭제 시 타이머 정리
      const obs = new MutationObserver(() => {
        if (!card.isConnected) {
          clearInterval(timer);
          obs.disconnect();
        }
      });
      obs.observe(chatEl, { childList: true });
    }

    chatEl.appendChild(card);
    chatEl.scrollTop = chatEl.scrollHeight;
  };

  // verdict_required 전용 진입점
  const renderVerdictRequired = (event) => {
    render({ ...event, _verdict_required: true });
  };

  const handleAction = (action, cardEl) => {
    const hint = cardEl.querySelector(".vr-hint")?.value?.trim() || null;
    if (action === "manual-approve") {
      window.APP?.send?.({ type: "manual_verdict", decision: "APPROVED" });
      finishCard(cardEl, "✅ 그대로 승인됨");
    } else if (action === "manual-retry") {
      window.APP?.send?.({
        type: "manual_verdict",
        decision: "RETRY",
        hint,
      });
      finishCard(cardEl, "🔄 재시도 요청");
    } else if (action === "manual-reject") {
      window.APP?.send?.({ type: "manual_verdict", decision: "REJECT" });
      finishCard(cardEl, "❌ 거부 — 종료");
    } else if (action === "open-settings-models") {
      window.SETTINGS?.show?.();
      setTimeout(() => {
        document.querySelector('.tab[data-tab="tab-models"]')?.click();
      }, 50);
    } else if (action === "open-settings-prompts") {
      window.SETTINGS?.show?.();
      setTimeout(() => {
        document.querySelector('.tab[data-tab="tab-prompts"]')?.click();
      }, 50);
    } else if (action === "switch-to-ollama") {
      const sel = document.getElementById("backend-select");
      if (sel) {
        sel.value = "ollama";
        sel.dispatchEvent(new Event("change"));
      }
    }
  };

  const finishCard = (cardEl, msg) => {
    const head = cardEl.querySelector(".err-msg");
    if (head) head.textContent = msg;
    cardEl.querySelectorAll(".hint-action, .vr-hint").forEach((el) => {
      el.disabled = true;
    });
    const cd = cardEl.querySelector(".vr-countdown");
    if (cd) cd.remove();
  };

  const escapeHtml = (s) =>
    String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const escapeAttr = (s) => escapeHtml(s).replace(/"/g, "&quot;");

  return { render, renderVerdictRequired };
})();

window.ERROR_PANEL = ERROR_PANEL;
