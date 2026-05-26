// 설정 모달 — 모델 매핑, 커스텀 프롬프트, 백엔드 상태

const SETTINGS = (() => {
  const modal = document.getElementById("settings-modal");
  const btnOpen = document.getElementById("btn-settings");
  const btnRefresh = document.getElementById("btn-refresh-backend");

  const show = () => {
    modal.hidden = false;
    refreshAll();
    const firstFocus = modal.querySelector(".tab.active") || modal.querySelector("[data-close]");
    firstFocus?.focus();
  };
  const hide = () => {
    modal.hidden = true;
  };
  const isOpen = () => !modal.hidden;

  btnOpen.onclick = show;
  modal.querySelectorAll("[data-close]").forEach((b) => (b.onclick = hide));
  modal.addEventListener("click", (e) => {
    if (e.target === modal) hide();
  });

  modal.querySelectorAll(".tab").forEach((tab) => {
    tab.onclick = () => {
      modal.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      modal.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(tab.dataset.tab).classList.add("active");
    };
  });

  const renderModels = async () => {
    const backend = document.getElementById("backend-select").value;
    document.getElementById("models-backend-label").textContent = backend;
    const data = await fetch(`/api/models?backend=${backend}`).then((r) => r.json());
    const wrap = document.getElementById("models-list");
    wrap.innerHTML = "";
    data.models.forEach((m) => {
      const row = document.createElement("div");
      row.className = "model-row";
      row.innerHTML = `
        <label>${escapeHtml(m.display)} <small>기본: ${escapeHtml(m.default)}${m.is_custom ? " · <span style='color:var(--warn)'>커스텀</span>" : ""}</small></label>
        <input type="text" value="${escapeAttr(m.model)}" data-agent="${m.agent}" spellcheck="false" />
        <div class="row-actions">
          <span class="ok" hidden>✓ 저장됨</span>
          <button class="btn-ghost sm" data-reset>기본값</button>
          <button class="btn-primary sm" data-save>저장</button>
        </div>
      `;
      const input = row.querySelector("input");
      const okLabel = row.querySelector(".ok");
      row.querySelector("[data-save]").onclick = async () => {
        try {
          await fetch("/api/models", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ backend, agent: m.agent, model: input.value }),
          });
          okLabel.hidden = false;
          setTimeout(() => (okLabel.hidden = true), 1600);
          TOAST.ok(`${m.display} → ${input.value}`);
        } catch {
          TOAST.err("저장 실패");
        }
      };
      row.querySelector("[data-reset]").onclick = () => {
        input.value = m.default;
      };
      input.addEventListener("keydown", (e) => {
        if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
          e.preventDefault();
          row.querySelector("[data-save]").click();
        }
      });
      wrap.appendChild(row);
    });
  };

  const renderPrompts = async () => {
    const data = await fetch("/api/prompts").then((r) => r.json());
    const wrap = document.getElementById("prompts-list");
    wrap.innerHTML = "";
    data.forEach((p) => {
      const row = document.createElement("div");
      row.className = "prompt-row";
      row.innerHTML = `
        <label>${escapeHtml(p.display)}${p.is_custom ? " <small style='color:var(--warn)'>(커스텀)</small>" : ""}</label>
        <textarea spellcheck="false"></textarea>
        <div class="row-actions">
          <span class="ok" hidden>✓ 저장됨</span>
          <button class="btn-ghost sm" data-reset>기본값 복원</button>
          <button class="btn-primary sm" data-save>저장</button>
        </div>
      `;
      const ta = row.querySelector("textarea");
      ta.value = p.prompt;
      const okLabel = row.querySelector(".ok");
      row.querySelector("[data-save]").onclick = async () => {
        try {
          await fetch(`/api/prompts/${p.agent}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ prompt: ta.value }),
          });
          okLabel.hidden = false;
          setTimeout(() => (okLabel.hidden = true), 1600);
          TOAST.ok(`${p.display} 프롬프트 저장`);
        } catch {
          TOAST.err("저장 실패");
        }
      };
      row.querySelector("[data-reset]").onclick = async () => {
        await fetch(`/api/prompts/${p.agent}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt: "" }),
        });
        await renderPrompts();
        TOAST.ok(`${p.display} 프롬프트 복원`);
      };
      wrap.appendChild(row);
    });
  };

  const renderBackends = async () => {
    const data = await fetch("/api/backends/status").then((r) => r.json());
    const wrap = document.getElementById("backend-detail");
    wrap.innerHTML = "";
    for (const [name, info] of Object.entries(data.backends)) {
      const row = document.createElement("div");
      row.className = "backend-row";
      const status = info.ok ? "✅" : "❌";
      const color = info.ok ? "var(--ok)" : "var(--err)";
      const emoji = name === "ollama" ? "🦙" : "🍎";
      row.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center">
          <strong style="color:${color}">${status} ${emoji} ${name}</strong>
          ${name === data.current ? "<small style='color:var(--accent)'>● 현재 사용중</small>" : ""}
        </div>
        <p style="color:var(--text-2);font-size:12.5px;margin:6px 0 0;white-space:pre-wrap">${escapeHtml(info.message)}</p>
      `;
      wrap.appendChild(row);
    }

    // Ollama 모델 관리 섹션
    if (data.backends.ollama && data.backends.ollama.ok) {
      const box = document.createElement("div");
      box.className = "backend-row";
      box.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
          <strong>🦙 설치된 Ollama 모델</strong>
          <button class="btn-primary sm" id="btn-add-model">+ 새 모델</button>
        </div>
        <div id="ollama-models-list" class="ollama-models">로딩…</div>
        <div id="ollama-pull-box" hidden class="wiz-pull-progress">
          <div class="wiz-pull-bar"><span></span></div>
          <div class="wiz-pull-text">대기 중…</div>
        </div>
      `;
      wrap.appendChild(box);

      try {
        const ml = await fetch("/api/ollama/models").then((r) => r.json());
        const list = document.getElementById("ollama-models-list");
        if (!ml.models.length) {
          list.innerHTML = `<p class="hint">설치된 모델이 없습니다.</p>`;
        } else {
          list.innerHTML = ml.models
            .map(
              (m) => `
            <div class="ollama-model-row">
              <code>${escapeHtml(m)}</code>
              <button class="btn-ghost sm" data-del-model="${escapeAttr(m)}">🗑</button>
            </div>
          `,
            )
            .join("");
          list.querySelectorAll("[data-del-model]").forEach((b) => {
            b.onclick = async () => {
              const name = b.dataset.delModel;
              if (!confirm(`모델 "${name}" 삭제?`)) return;
              try {
                await fetch(
                  `/api/ollama/models/${encodeURIComponent(name)}`,
                  { method: "DELETE" },
                );
                TOAST.ok(`${name} 삭제됨`);
                renderBackends();
              } catch {
                TOAST.err("삭제 실패");
              }
            };
          });
        }
      } catch {
        document.getElementById("ollama-models-list").innerHTML =
          "<p class='hint'>모델 조회 실패</p>";
      }

      document.getElementById("btn-add-model").onclick = async () => {
        const name = prompt("추가할 모델 이름 (예: llama3.2:3b)");
        if (!name) return;
        const box = document.getElementById("ollama-pull-box");
        const bar = box.querySelector(".wiz-pull-bar span");
        const text = box.querySelector(".wiz-pull-text");
        box.hidden = false;
        try {
          const resp = await fetch("/api/setup/pull-model", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ model: name }),
          });
          const reader = resp.body.getReader();
          const decoder = new TextDecoder();
          let buf = "";
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buf += decoder.decode(value, { stream: true });
            const lines = buf.split("\n");
            buf = lines.pop() || "";
            for (const line of lines) {
              if (!line.trim()) continue;
              try {
                const data = JSON.parse(line);
                if (data.total && data.completed) {
                  const pct = Math.round((data.completed / data.total) * 100);
                  bar.style.width = pct + "%";
                  text.textContent = `${data.status || "다운로드"} · ${pct}%`;
                } else if (data.status) {
                  text.textContent = data.status;
                }
              } catch {}
            }
          }
          text.textContent = "✅ 완료";
          bar.style.width = "100%";
          setTimeout(() => renderBackends(), 800);
        } catch (e) {
          text.textContent = `❌ 실패: ${e}`;
        }
      };
    }
  };

  if (btnRefresh) btnRefresh.onclick = renderBackends;

  const refreshAll = async () => {
    await Promise.all([renderModels(), renderPrompts(), renderBackends()]);
  };

  const escapeHtml = (s) =>
    String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const escapeAttr = (s) => escapeHtml(s).replace(/"/g, "&quot;");

  return { show, hide, isOpen, refreshAll };
})();

window.SETTINGS = SETTINGS;
