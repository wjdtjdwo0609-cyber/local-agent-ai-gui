// 마크다운 렌더링 — marked + DOMPurify + highlight.js.
// LLM 출력에 포함된 `code lang path` 헤더를 파일 경로로 인식.

const MD = (() => {
  if (!window.marked || !window.DOMPurify) {
    return { render: (s) => escapeHtml(s) };
  }

  const renderer = new marked.Renderer();

  // 코드 블록: ```lang path\n... 를 파일 블록으로, 아니면 일반 코드 블록으로 렌더
  renderer.code = (tok) => {
    let code, rawInfo, path = "", lang = "";

    // marked v12 passes an object; older APIs pass positional args
    if (typeof tok === "object" && tok !== null) {
      code = tok.text ?? "";
      rawInfo = tok.lang ?? "";
    } else {
      code = arguments.length > 0 ? arguments[0] : "";
      rawInfo = arguments.length > 1 ? arguments[1] : "";
    }

    if (rawInfo) {
      const [l, ...rest] = rawInfo.split(/\s+/);
      lang = l || "";
      path = rest.join(" ").trim();
    }

    const hlLang =
      lang && hljs.getLanguage(lang)
        ? lang
        : hljs.getLanguage(
            { js: "javascript", ts: "typescript", py: "python", sh: "bash" }[lang]
          )
        ? { js: "javascript", ts: "typescript", py: "python", sh: "bash" }[lang]
        : null;

    let highlighted;
    try {
      highlighted = hlLang
        ? hljs.highlight(code, { language: hlLang, ignoreIllegals: true }).value
        : escapeHtml(code);
    } catch {
      highlighted = escapeHtml(code);
    }

    const headLeft = `
      <span class="lang">${escapeHtml(lang || "text")}</span>
      ${path ? `<span class="path">${escapeHtml(path)}</span>` : ""}
    `;
    const copyBtn = `
      <button class="code-copy" type="button" data-code-copy>
        <svg class="icon sm"><use href="#i-copy"/></svg>
        <span>복사</span>
      </button>
    `;
    return `
      <div class="code-block">
        <div class="code-head">
          <div>${headLeft}</div>
          ${copyBtn}
        </div>
        <pre><code class="hljs language-${escapeAttr(lang)}">${highlighted}</code></pre>
      </div>
    `;
  };

  renderer.link = (tok) => {
    const href = typeof tok === "object" ? tok.href : arguments[0];
    const title = typeof tok === "object" ? tok.title : arguments[1];
    const text = typeof tok === "object" ? tok.text : arguments[2];
    const safeHref = /^(https?:|mailto:|#)/.test(href || "") ? href : "#";
    return `<a href="${escapeAttr(safeHref)}" rel="noopener noreferrer" target="_blank"${
      title ? ` title="${escapeAttr(title)}"` : ""
    }>${text}</a>`;
  };

  marked.setOptions({
    renderer,
    gfm: true,
    breaks: false,
    headerIds: false,
    mangle: false,
  });

  const render = (raw) => {
    if (!raw) return "";
    let html;
    try {
      html = marked.parse(raw);
    } catch {
      html = escapeHtml(raw);
    }
    return DOMPurify.sanitize(html, {
      ADD_ATTR: ["target"],
      ADD_TAGS: ["svg", "use", "path", "rect"],
    });
  };

  return { render, renderer };
})();

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
function escapeAttr(s) {
  return escapeHtml(s).replace(/"/g, "&quot;");
}

// 전역 위임: 코드 블록 복사 버튼
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-code-copy]");
  if (!btn) return;
  const block = btn.closest(".code-block");
  if (!block) return;
  const code = block.querySelector("pre code");
  if (!code) return;
  navigator.clipboard.writeText(code.innerText).then(() => {
    btn.classList.add("copied");
    const label = btn.querySelector("span");
    if (label) {
      const old = label.textContent;
      label.textContent = "복사됨";
      setTimeout(() => {
        label.textContent = old;
        btn.classList.remove("copied");
      }, 1500);
    }
  });
});

window.MD = MD;
