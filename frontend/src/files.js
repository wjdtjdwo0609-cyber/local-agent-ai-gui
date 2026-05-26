// 워크스페이스 파일 트리 — 폴더 중첩 + CodeMirror 뷰어

const FILES = (() => {
  const tree = document.getElementById("file-tree");
  const modal = document.getElementById("file-modal");
  const modalTitle = document.getElementById("file-modal-title");
  const viewerEl = document.getElementById("file-viewer");
  const btnRefresh = document.getElementById("btn-refresh-files");
  const btnRunWorkspace = document.getElementById("btn-run-workspace");
  const btnCopy = document.getElementById("btn-copy-file");
  let cm = null;
  let currentSession = null;
  let currentContent = "";
  let currentPath = "";
  let latestEntries = [];
  const expanded = new Set();

  const modeFor = (path) => {
    if (path.endsWith(".py")) return "python";
    if (/\.(js|jsx|ts|tsx|mjs|cjs)$/.test(path)) return "javascript";
    if (/\.(html?|htm|vue|svelte)$/.test(path)) return "htmlmixed";
    if (path.endsWith(".css")) return "css";
    if (/\.(sh|bash|zsh|command)$/.test(path)) return "shell";
    if (path.endsWith(".md")) return "markdown";
    if (/\.(xml|svg)$/.test(path)) return "xml";
    return "text/plain";
  };

  const setSession = (sid) => {
    currentSession = sid;
    refresh();
  };

  const refresh = async () => {
    if (!currentSession) return;
    try {
      const data = await fetch(`/api/workspace/${currentSession}`).then((r) => r.json());
      latestEntries = data.entries || [];
      renderTree(data.entries || []);
    } catch {
      latestEntries = [];
      tree.innerHTML = `<div class="tree-empty">로드 실패</div>`;
    }
  };

  // flat [{path: "a/b/c.js", size}] → nested tree
  const buildTree = (entries) => {
    const root = { _children: new Map() };
    for (const e of entries) {
      const parts = e.path.split("/");
      let node = root;
      parts.forEach((part, i) => {
        if (!node._children.has(part)) {
          node._children.set(part, {
            name: part,
            path: parts.slice(0, i + 1).join("/"),
            isFile: i === parts.length - 1,
            size: i === parts.length - 1 ? e.size : 0,
            _children: new Map(),
          });
        }
        node = node._children.get(part);
      });
    }
    return root;
  };

  const renderTree = (entries) => {
    if (!entries.length) {
      tree.innerHTML = `<div class="tree-empty">(비어 있음)</div>`;
      return;
    }
    const root = buildTree(entries);
    tree.innerHTML = "";
    tree.appendChild(renderNode(root, true));
  };

  const renderNode = (node, isRoot) => {
    const ul = document.createElement("ul");
    const kids = [...node._children.values()].sort((a, b) => {
      if (a.isFile !== b.isFile) return a.isFile ? 1 : -1;
      return a.name.localeCompare(b.name);
    });
    for (const child of kids) {
      const li = document.createElement("li");
      const row = document.createElement("div");
      row.className = `tree-row ${child.isFile ? "is-file" : "is-folder"}`;
      const isOpen = !child.isFile && (isRoot || expanded.has(child.path));
      row.classList.add(isOpen ? "expanded" : "collapsed");
      row.innerHTML = `
        <svg class="icon chev" viewBox="0 0 24 24"><path d="M9 18l6-6-6-6" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round"/></svg>
        <svg class="icon sm"><use href="#${child.isFile ? "i-file" : "i-folder"}"/></svg>
        <span class="name" title="${child.path}">${escapeHtml(child.name)}</span>
        ${child.isFile ? `<span class="size">${formatSize(child.size)}</span>` : ""}
        ${child.isFile ? `
          <span class="tree-actions">
            <button class="tree-act run" data-act="run" title="실행/미리보기">▶</button>
            <button class="tree-act" data-act="download" title="다운로드">⬇</button>
            <button class="tree-act" data-act="reveal" title="Finder에서 보기">🗂</button>
            <button class="tree-act" data-act="vscode" title="VS Code로 열기">💻</button>
            <button class="tree-act" data-act="copy" title="복사">📋</button>
          </span>
        ` : ""}
      `;
      li.appendChild(row);
      if (!child.isFile) {
        const sub = renderNode(child, false);
        if (!isOpen) sub.style.display = "none";
        li.appendChild(sub);
        row.addEventListener("click", () => {
          const open = row.classList.toggle("expanded");
          row.classList.toggle("collapsed", !open);
          sub.style.display = open ? "" : "none";
          if (open) expanded.add(child.path);
          else expanded.delete(child.path);
        });
      } else {
        row.addEventListener("click", (e) => {
          const actBtn = e.target.closest(".tree-act");
          if (actBtn) {
            e.stopPropagation();
            handleAction(actBtn.dataset.act, child.path);
            return;
          }
          openFile(child.path);
        });
      }
      ul.appendChild(li);
    }
    return ul;
  };

  const RUNNABLE_PREVIEW = [".html", ".htm", ".svg"];
  const RUNNABLE_SUBPROCESS = [".py", ".sh", ".bash", ".command", ".js", ".mjs", ".cjs", ".ts"];

  const handleAction = async (act, path) => {
    if (!currentSession) return;
    if (act === "run") {
      const ext = (path.match(/\.[^./]+$/) || [""])[0].toLowerCase();
      if (RUNNABLE_PREVIEW.includes(ext)) {
        openPreview(path);
      } else if (RUNNABLE_SUBPROCESS.includes(ext)) {
        await runCommand({ path, label: path });
      } else {
        TOAST.warn(`실행 지원 안 함: ${ext || "확장자 없음"}`);
      }
      return;
    }
    if (act === "download") {
      const url = `/api/workspace/${currentSession}/download?path=${encodeURIComponent(path)}`;
      window.open(url, "_blank");
    } else if (act === "reveal") {
      try {
        await fetch(`/api/workspace/${currentSession}/reveal`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path }),
        });
        TOAST.ok("Finder에서 열림");
      } catch {
        TOAST.err("Finder 열기 실패");
      }
    } else if (act === "vscode") {
      try {
        const revealInfo = await fetch(`/api/workspace/${currentSession}/reveal`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path, dryRun: true }),
        });
        const abs = revealInfo.ok ? (await revealInfo.json()).path : null;
        if (abs) {
          window.location.href = `vscode://file/${abs}`;
        } else {
          TOAST.warn("VS Code URI 변환 실패");
        }
      } catch {
        TOAST.err("VS Code 열기 실패");
      }
    } else if (act === "copy") {
      try {
        const data = await fetch(
          `/api/workspace/${currentSession}/file?path=${encodeURIComponent(path)}`,
        ).then((r) => r.json());
        await navigator.clipboard.writeText(data.content || "");
        TOAST.ok(`${path} 복사됨`);
      } catch {
        TOAST.err("복사 실패");
      }
    }
  };

  const downloadAll = () => {
    if (!currentSession) return;
    window.open(`/api/workspace/${currentSession}/download`, "_blank");
  };

  const encodePreviewPath = (path) =>
    String(path)
      .split("/")
      .map((part) => encodeURIComponent(part))
      .join("/");

  const openPreview = (path) => {
    if (!currentSession) return;
    const url = `/preview/${encodeURIComponent(currentSession)}/${encodePreviewPath(path)}`;
    window.open(url, "_blank", "noopener,noreferrer,width=1000,height=720");
  };

  const executeRunOption = async (option) => {
    if (option.kind === "preview") {
      openPreview(option.path);
      return;
    }
    await runCommand({
      command: option.command,
      cwd: option.cwd,
      label: option.label,
      timeout_sec: option.timeout_sec,
    });
  };

  const runWorkspace = async () => {
    if (!currentSession) return;
    try {
      const resp = await fetch(`/api/workspace/${currentSession}/run-options`);
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.message || "실행 옵션 로드 실패");
      const options = data.options || [];
      if (!options.length) {
        TOAST.warn(latestEntries.length ? "실행 가능한 진입점을 찾지 못함" : "워크스페이스가 비어 있음");
        return;
      }
      if (options.length === 1 && options[0].kind !== "install") {
        await executeRunOption(options[0]);
        return;
      }
      showRunOptions(options);
    } catch (e) {
      TOAST.err(`실행 옵션 로드 실패: ${e.message || e}`);
    }
  };

  const showRunOptions = (options) => {
    const overlay = document.createElement("div");
    overlay.className = "modal";
    overlay.setAttribute("role", "dialog");
    overlay.innerHTML = `
      <div class="modal-card wide run-options-card">
        <header>
          <h2>프로젝트 실행</h2>
          <button class="icon-btn" data-close aria-label="닫기"><svg class="icon"><use href="#i-x"/></svg></button>
        </header>
        <div class="run-options-list">
          ${options
            .map((o, idx) => {
              const detail = o.command ? o.command.join(" ") : o.path || "";
              return `
                <button class="run-option ${o.primary ? "primary" : ""}" data-index="${idx}">
                  <span class="run-option-kind">${escapeHtml(kindLabel(o.kind))}</span>
                  <strong>${escapeHtml(o.label)}</strong>
                  <code>${escapeHtml(detail)}</code>
                </button>
              `;
            })
            .join("")}
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    const close = () => overlay.remove();
    overlay.querySelector("[data-close]").onclick = close;
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) close();
    });
    overlay.querySelectorAll(".run-option").forEach((btn) => {
      btn.onclick = async () => {
        const option = options[Number(btn.dataset.index)];
        close();
        await executeRunOption(option);
      };
    });
  };

  const kindLabel = (kind) => {
    if (kind === "preview") return "Preview";
    if (kind === "install") return "Install";
    return "Run";
  };

  const runCommand = async ({ path, command, cwd, label, timeout_sec }) => {
    if (!currentSession) return;
    const title = label || path || (command || []).join(" ");
    // 결과 모달 준비
    const overlay = document.createElement("div");
    overlay.className = "modal";
    overlay.setAttribute("role", "dialog");
    overlay.innerHTML = `
      <div class="modal-card wide run-result-card">
        <header>
          <h2>▶ 실행: <code>${escapeHtml(title)}</code></h2>
          <button class="icon-btn" data-close aria-label="닫기"><svg class="icon"><use href="#i-x"/></svg></button>
        </header>
        <div class="run-status">⏳ 실행 중…</div>
        <div class="run-output" hidden>
          <div class="run-section">
            <div class="run-section-head">
              <strong>stdout</strong>
              <button class="btn-ghost sm run-copy" data-src="stdout">복사</button>
            </div>
            <pre class="run-stdout"></pre>
          </div>
          <div class="run-section">
            <div class="run-section-head">
              <strong>stderr</strong>
              <button class="btn-ghost sm run-copy" data-src="stderr">복사</button>
            </div>
            <pre class="run-stderr"></pre>
          </div>
          <div class="run-meta"></div>
        </div>
      </div>
    `;
    document.body.appendChild(overlay);
    const close = () => overlay.remove();
    overlay.querySelector("[data-close]").onclick = close;
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) close();
    });

    try {
      const resp = await fetch(`/api/workspace/${currentSession}/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path, command, cwd, label, timeout_sec }),
      });
      const data = await resp.json();
      const status = overlay.querySelector(".run-status");
      const out = overlay.querySelector(".run-output");
      if (!resp.ok) {
        status.innerHTML = `<span style="color:var(--err)">❌ ${escapeHtml(data.message || "실행 실패")}</span>`;
        return;
      }
      status.remove();
      out.hidden = false;
      const ok = data.returncode === 0;
      overlay.querySelector(".run-stdout").textContent = data.stdout || "(비어있음)";
      overlay.querySelector(".run-stderr").textContent = data.stderr || "(비어있음)";
      overlay.querySelector(".run-meta").innerHTML = `
        <span class="${ok ? "run-ok" : "run-fail"}">
          ${ok ? "✅ 성공" : "❌ 실패"} · returncode ${data.returncode}
        </span>
        <span class="run-cmd">${escapeHtml(data.cmd)}</span>
        <span class="run-cmd">cwd ${escapeHtml(data.cwd || ".")}</span>
        <span>${escapeHtml(`${data.elapsed_ms || 0}ms`)}</span>
        ${data.timed_out ? '<span class="run-warn">⏰ 타임아웃</span>' : ""}
        ${data.truncated ? '<span class="run-warn">📏 출력 제한 초과로 잘림</span>' : ""}
      `;
      overlay.querySelectorAll(".run-copy").forEach((b) => {
        b.onclick = () => {
          const src = b.dataset.src === "stdout" ? data.stdout : data.stderr;
          navigator.clipboard.writeText(src || "");
          b.textContent = "✓ 복사됨";
          setTimeout(() => (b.textContent = "복사"), 1200);
        };
      });
    } catch (e) {
      overlay.querySelector(".run-status").innerHTML =
        `<span style="color:var(--err)">❌ 네트워크 오류: ${e}</span>`;
    }
  };

  const formatSize = (b) => {
    if (b < 1024) return `${b}B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)}K`;
    return `${(b / 1024 / 1024).toFixed(1)}M`;
  };

  const openFile = async (path) => {
    if (!currentSession) return;
    try {
      const data = await fetch(
        `/api/workspace/${currentSession}/file?path=${encodeURIComponent(path)}`
      ).then((r) => r.json());
      modalTitle.textContent = path;
      currentPath = path;
      currentContent = data.content || "";
      modal.hidden = false;
      if (!cm) {
        cm = CodeMirror.fromTextArea(viewerEl, {
          lineNumbers: true,
          theme: "dracula",
          readOnly: true,
          mode: modeFor(path),
          lineWrapping: false,
        });
      } else {
        cm.setOption("mode", modeFor(path));
      }
      cm.setValue(currentContent);
      setTimeout(() => cm.refresh(), 50);
      document.getElementById("palette-query")?.blur();
    } catch {
      TOAST.err("파일 로드 실패");
    }
  };

  modal.querySelectorAll("[data-close]").forEach((b) => (b.onclick = () => (modal.hidden = true)));
  modal.addEventListener("click", (e) => {
    if (e.target === modal) modal.hidden = true;
  });

  if (btnRefresh) btnRefresh.onclick = refresh;
  if (btnRunWorkspace) btnRunWorkspace.onclick = runWorkspace;
  if (btnCopy)
    btnCopy.onclick = () => {
      if (!currentContent) return;
      navigator.clipboard.writeText(currentContent).then(() => TOAST.ok(`${currentPath} 복사됨`));
    };

  const btnDownloadAll = document.getElementById("btn-download-all");
  if (btnDownloadAll) btnDownloadAll.onclick = () => downloadAll();

  const btnRevealWs = document.getElementById("btn-reveal-workspace");
  if (btnRevealWs) {
    btnRevealWs.onclick = async () => {
      if (!currentSession) return;
      try {
        await fetch(`/api/workspace/${currentSession}/reveal`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({}),
        });
        TOAST.ok("Finder에서 열림");
      } catch {
        TOAST.err("Finder 열기 실패");
      }
    };
  }

  const escapeHtml = (s) =>
    String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  return {
    setSession,
    refresh,
    openFile,
    downloadAll,
    isModalOpen: () => !modal.hidden,
    closeModal: () => (modal.hidden = true),
  };
})();

window.FILES = FILES;
