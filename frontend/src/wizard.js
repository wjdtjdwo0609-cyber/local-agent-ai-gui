// 최초 실행 setup wizard — 4 스텝

const WIZARD = (() => {
  const LS_KEY = "localagent.onboarded";
  let modal = null;
  let state = { backend: "ollama", detect: null, step: 1 };

  const isDone = () => localStorage.getItem(LS_KEY) === "1";
  const markDone = () => localStorage.setItem(LS_KEY, "1");
  const reset = () => localStorage.removeItem(LS_KEY);

  const show = async () => {
    if (modal) return;
    modal = document.createElement("div");
    modal.className = "modal wizard-modal";
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.innerHTML = `
      <div class="modal-card wizard-card">
        <header>
          <h2>👋 처음 오신 것을 환영합니다</h2>
          <button class="icon-btn" id="wiz-skip" aria-label="건너뛰기">
            <svg class="icon"><use href="#i-x"/></svg>
          </button>
        </header>
        <div class="wiz-progress">
          <div class="wiz-step-dot active" data-step="1">1</div>
          <div class="wiz-step-line"></div>
          <div class="wiz-step-dot" data-step="2">2</div>
          <div class="wiz-step-line"></div>
          <div class="wiz-step-dot" data-step="3">3</div>
          <div class="wiz-step-line"></div>
          <div class="wiz-step-dot" data-step="4">4</div>
        </div>
        <div class="wiz-body" id="wiz-body"></div>
      </div>
    `;
    document.body.appendChild(modal);
    modal.querySelector("#wiz-skip").onclick = () => {
      markDone();
      close();
    };
    state.detect = await fetch("/api/setup/detect").then((r) => r.json()).catch(() => null);
    goto(1);
  };

  const close = () => {
    if (!modal) return;
    modal.remove();
    modal = null;
  };

  const goto = (step) => {
    state.step = step;
    modal.querySelectorAll(".wiz-step-dot").forEach((d) => {
      const s = parseInt(d.dataset.step, 10);
      d.classList.toggle("active", s === step);
      d.classList.toggle("done", s < step);
    });
    const body = modal.querySelector("#wiz-body");
    if (step === 1) body.innerHTML = renderStep1();
    else if (step === 2) body.innerHTML = renderStep2();
    else if (step === 3) body.innerHTML = renderStep3();
    else if (step === 4) body.innerHTML = renderStep4();
    bindStep(step);
  };

  // --- Step 1: 백엔드 선택 ---
  const renderStep1 = () => `
    <h3>어떤 백엔드를 사용하시겠어요?</h3>
    <p class="hint">로컬 AI 모델을 실행하는 방식을 선택합니다. 나중에 언제든 바꿀 수 있습니다.</p>
    <div class="wiz-choices">
      <label class="wiz-choice ${state.backend === "ollama" ? "selected" : ""}">
        <input type="radio" name="backend" value="ollama" ${state.backend === "ollama" ? "checked" : ""} />
        <div class="wiz-choice-body">
          <div class="wiz-choice-title">🦙 Ollama <span class="wiz-recommended">추천</span></div>
          <div class="wiz-choice-desc">가장 많이 쓰는 모델이 바로 돌아감. macOS/Linux/Windows 호환.</div>
        </div>
      </label>
      <label class="wiz-choice ${state.backend === "mlx" ? "selected" : ""}">
        <input type="radio" name="backend" value="mlx" ${state.backend === "mlx" ? "checked" : ""} />
        <div class="wiz-choice-body">
          <div class="wiz-choice-title">🍎 MLX (Apple Silicon 전용)</div>
          <div class="wiz-choice-desc">M1/M2/M3/M4 네이티브. 속도 빠르지만 Hugging Face에서 직접 다운로드.</div>
        </div>
      </label>
    </div>
    <div class="wiz-actions">
      <button class="btn-ghost" id="wiz-skip-2">나중에</button>
      <button class="btn-primary" id="wiz-next">다음 →</button>
    </div>
  `;

  // --- Step 2: 설치 감지 ---
  const renderStep2 = () => {
    const d = state.detect || {};
    if (state.backend === "ollama") {
      const o = d.ollama || {};
      const installed = o.installed;
      const running = o.running;
      return `
        <h3>Ollama 상태를 확인 중입니다</h3>
        <div class="wiz-check ${installed ? "ok" : "warn"}">
          <span class="wiz-check-icon">${installed ? "✅" : "⚠️"}</span>
          <div>
            <strong>설치됨?</strong>
            ${installed ? "<span>감지됨</span>" : `
              <span>감지 안됨 — 터미널에 붙여넣으세요</span>
              <div class="hint-cmd">
                <code>brew install ollama</code>
                <button class="hint-copy" data-cmd="brew install ollama">복사</button>
              </div>
            `}
          </div>
        </div>
        <div class="wiz-check ${running ? "ok" : "warn"}">
          <span class="wiz-check-icon">${running ? "✅" : "⚠️"}</span>
          <div>
            <strong>서버 기동 중?</strong>
            ${running ? "<span>OK</span>" : `
              <span>기동되지 않음</span>
              ${installed ? `<button class="btn-primary sm" id="wiz-start-ollama" style="margin-top:6px">🚀 자동 기동</button>` : ""}
            `}
          </div>
        </div>
        <div class="wiz-actions">
          <button class="btn-ghost" id="wiz-back">← 이전</button>
          <button class="btn-ghost" id="wiz-recheck">🔄 다시 확인</button>
          <button class="btn-primary" id="wiz-next" ${running ? "" : "disabled"}>다음 →</button>
        </div>
      `;
    }
    // MLX
    const m = d.mlx || {};
    return `
      <h3>MLX 환경 확인</h3>
      <div class="wiz-check ${m.available ? "ok" : "warn"}">
        <span class="wiz-check-icon">${m.available ? "✅" : "⚠️"}</span>
        <div>
          <strong>mlx-lm 설치됨?</strong>
          ${m.available ? `<span>${m.message}</span>` : `
            <span>${m.message}</span>
            <div class="hint-cmd">
              <code>./.venv/bin/pip install -r requirements-mlx.txt</code>
              <button class="hint-copy" data-cmd="./.venv/bin/pip install -r requirements-mlx.txt">복사</button>
            </div>
          `}
        </div>
      </div>
      <div class="wiz-actions">
        <button class="btn-ghost" id="wiz-back">← 이전</button>
        <button class="btn-ghost" id="wiz-recheck">🔄 다시 확인</button>
        <button class="btn-primary" id="wiz-next" ${m.available ? "" : "disabled"}>다음 →</button>
      </div>
    `;
  };

  // --- Step 3: 모델 다운로드 (Ollama만) ---
  const renderStep3 = () => {
    if (state.backend !== "ollama") {
      return `
        <h3>모델은 첫 요청 시 자동 다운로드됩니다</h3>
        <p class="hint">MLX는 Hugging Face에서 첫 사용 시 자동으로 받습니다 (수 분 ~ 수십 분).</p>
        <div class="wiz-actions">
          <button class="btn-ghost" id="wiz-back">← 이전</button>
          <button class="btn-primary" id="wiz-next">다음 →</button>
        </div>
      `;
    }
    const installed = (state.detect?.ollama?.installed_models) || [];
    const needed = [
      { name: "gemma4:26b", size: "18GB", roles: "PM · QA" },
      { name: "gemma4:31b", size: "20GB", roles: "Architect" },
      { name: "deepseek-r1:70b", size: "40GB", roles: "Developer" },
    ];
    const rows = needed.map((m) => {
      const has = installed.some((i) => i.startsWith(m.name.split(":")[0]));
      return `
        <div class="wiz-model-row" data-model="${m.name}">
          <div class="wiz-model-head">
            <span class="wiz-model-name">${has ? "✅" : "⬇"} ${m.name}</span>
            <span class="wiz-model-meta">${m.size} · ${m.roles}</span>
          </div>
          ${has ? "" : `
            <div class="hint-cmd">
              <code>ollama pull ${m.name}</code>
              <button class="hint-copy" data-cmd="ollama pull ${m.name}">복사</button>
              <button class="btn-primary sm wiz-pull-btn" data-model="${m.name}">인-앱 pull</button>
            </div>
            <div class="wiz-pull-progress" data-progress="${m.name}" hidden>
              <div class="wiz-pull-bar"><span></span></div>
              <div class="wiz-pull-text">대기 중…</div>
            </div>
          `}
        </div>
      `;
    }).join("");
    return `
      <h3>모델 준비</h3>
      <p class="hint">한 번 받으면 영구 저장됩니다. 이미 있는 건 ✅로 표시.</p>
      ${rows}
      <details class="wiz-details">
        <summary>왜 두 개 받나요?</summary>
        <p class="hint" style="margin-top:8px">
          분석·설계·검증은 27B 모델로 충분히 빠르고 정확합니다. 코드 작성만 더 큰 70B를 씁니다.
          디스크가 부족하면 설정 → 모델 매핑에서 모두 27B로 바꿔도 됩니다.
        </p>
      </details>
      <div class="wiz-actions">
        <button class="btn-ghost" id="wiz-back">← 이전</button>
        <button class="btn-primary" id="wiz-next">건너뛰고 시작하기 →</button>
      </div>
    `;
  };

  // --- Step 4: 샘플 요청 ---
  const renderStep4 = () => `
    <h3>🎉 준비 완료!</h3>
    <p class="hint">간단한 예제로 첫 실행을 해보세요. 원하지 않으면 닫고 직접 입력해도 됩니다.</p>
    <div class="wiz-samples">
      <button class="chip" data-sample="파이썬으로 간단한 TODO 리스트 CLI 만들어줘">🐍 TODO CLI</button>
      <button class="chip" data-sample="바닐라 JS로 계산기 웹앱 만들어줘">🧮 계산기</button>
      <button class="chip" data-sample="FastAPI로 URL 단축 서버 만들어줘">🔗 URL 단축</button>
    </div>
    <div class="wiz-actions">
      <button class="btn-ghost" id="wiz-back">← 이전</button>
      <button class="btn-primary" id="wiz-finish">시작하기</button>
    </div>
  `;

  const bindStep = (step) => {
    const body = modal.querySelector("#wiz-body");

    body.querySelectorAll('input[name="backend"]').forEach((r) => {
      r.onchange = () => {
        state.backend = r.value;
        goto(1);
      };
    });
    body.querySelectorAll(".hint-copy").forEach((b) => {
      b.onclick = async () => {
        await navigator.clipboard.writeText(b.dataset.cmd);
        b.textContent = "✓";
        setTimeout(() => (b.textContent = "복사"), 1200);
      };
    });

    const nextBtn = body.querySelector("#wiz-next");
    if (nextBtn) nextBtn.onclick = () => goto(step + 1);
    const backBtn = body.querySelector("#wiz-back");
    if (backBtn) backBtn.onclick = () => goto(step - 1);
    const skip2Btn = body.querySelector("#wiz-skip-2");
    if (skip2Btn) skip2Btn.onclick = () => { markDone(); close(); };

    const recheckBtn = body.querySelector("#wiz-recheck");
    if (recheckBtn) {
      recheckBtn.onclick = async () => {
        state.detect = await fetch("/api/setup/detect").then((r) => r.json());
        goto(step);
      };
    }

    const startOllama = body.querySelector("#wiz-start-ollama");
    if (startOllama) {
      startOllama.onclick = async () => {
        startOllama.disabled = true;
        startOllama.textContent = "⏳ 기동 중...";
        try {
          await fetch("/api/setup/start-ollama", { method: "POST" });
          state.detect = await fetch("/api/setup/detect").then((r) => r.json());
          goto(step);
          TOAST.ok("Ollama 기동됨");
        } catch {
          TOAST.err("자동 기동 실패 — 터미널에서 ollama serve 실행");
          startOllama.disabled = false;
          startOllama.textContent = "🚀 자동 기동";
        }
      };
    }

    body.querySelectorAll(".wiz-pull-btn").forEach((b) => {
      b.onclick = () => pullModel(b.dataset.model);
    });

    body.querySelectorAll("[data-sample]").forEach((chip) => {
      chip.onclick = () => {
        document.getElementById("input").value = chip.dataset.sample;
        document.getElementById("input").dispatchEvent(new Event("input"));
        markDone();
        close();
        document.getElementById("input").focus();
      };
    });

    const finish = body.querySelector("#wiz-finish");
    if (finish) finish.onclick = () => {
      markDone();
      close();
    };
  };

  const pullModel = async (model) => {
    const progressEl = modal.querySelector(`[data-progress="${model}"]`);
    const bar = progressEl.querySelector(".wiz-pull-bar span");
    const text = progressEl.querySelector(".wiz-pull-text");
    progressEl.hidden = false;
    try {
      const resp = await fetch("/api/setup/pull-model", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model }),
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
              text.textContent = `${data.status || "다운로드 중"} · ${pct}%`;
            } else if (data.status) {
              text.textContent = data.status;
            }
          } catch {}
        }
      }
      text.textContent = "✅ 완료";
      bar.style.width = "100%";
    } catch (e) {
      text.textContent = `❌ 실패: ${e}`;
    }
  };

  // 자동 호출
  const maybeShow = async () => {
    if (isDone()) return;
    // 초기 로드 후 한 번만
    setTimeout(show, 400);
  };

  document.addEventListener("DOMContentLoaded", maybeShow);

  return { show, close, reset, isDone };
})();

window.WIZARD = WIZARD;
