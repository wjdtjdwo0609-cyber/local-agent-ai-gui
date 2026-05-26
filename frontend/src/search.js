// ⌘F — 현재 세션 채팅 내 텍스트 검색

const SEARCH = (() => {
  const chatEl = () => document.getElementById("chat");
  let barEl = null;
  let matches = [];
  let cursor = 0;

  const open = () => {
    if (barEl) {
      barEl.querySelector("input").focus();
      return;
    }
    barEl = document.createElement("div");
    barEl.className = "search-bar";
    barEl.innerHTML = `
      <span class="search-icon">🔍</span>
      <input type="text" placeholder="채팅 내용 검색…" />
      <span class="search-count">0 / 0</span>
      <button class="search-prev" title="이전" aria-label="이전">↑</button>
      <button class="search-next" title="다음" aria-label="다음">↓</button>
      <button class="search-close" title="닫기" aria-label="닫기">✕</button>
    `;
    document.body.appendChild(barEl);
    const input = barEl.querySelector("input");
    input.addEventListener("input", () => {
      highlight(input.value);
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        if (e.shiftKey) prev();
        else next();
      } else if (e.key === "Escape") {
        close();
      }
    });
    barEl.querySelector(".search-prev").onclick = prev;
    barEl.querySelector(".search-next").onclick = next;
    barEl.querySelector(".search-close").onclick = close;
    input.focus();
  };

  const close = () => {
    clearHighlights();
    if (barEl) barEl.remove();
    barEl = null;
    matches = [];
    cursor = 0;
  };

  const clearHighlights = () => {
    chatEl()
      .querySelectorAll("mark.search-hit")
      .forEach((m) => {
        const txt = document.createTextNode(m.textContent);
        m.parentNode.replaceChild(txt, m);
      });
    chatEl().normalize();
  };

  const highlight = (query) => {
    clearHighlights();
    matches = [];
    if (!query.trim()) {
      barEl.querySelector(".search-count").textContent = "0 / 0";
      return;
    }
    const re = new RegExp(
      query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"),
      "gi",
    );
    const walker = document.createTreeWalker(chatEl(), NodeFilter.SHOW_TEXT, {
      acceptNode: (n) =>
        n.parentNode.closest(".search-bar") ||
        n.parentNode.closest("script, style")
          ? NodeFilter.FILTER_REJECT
          : NodeFilter.FILTER_ACCEPT,
    });
    const texts = [];
    while (walker.nextNode()) texts.push(walker.currentNode);
    for (const t of texts) {
      const str = t.nodeValue;
      if (!re.test(str)) continue;
      re.lastIndex = 0;
      const frag = document.createDocumentFragment();
      let last = 0;
      let m;
      while ((m = re.exec(str)) !== null) {
        if (m.index > last) frag.appendChild(document.createTextNode(str.slice(last, m.index)));
        const mark = document.createElement("mark");
        mark.className = "search-hit";
        mark.textContent = m[0];
        frag.appendChild(mark);
        matches.push(mark);
        last = m.index + m[0].length;
      }
      if (last < str.length) frag.appendChild(document.createTextNode(str.slice(last)));
      t.parentNode.replaceChild(frag, t);
    }
    cursor = 0;
    updateCount();
    if (matches.length) focus(0);
  };

  const focus = (i) => {
    matches.forEach((m) => m.classList.remove("current"));
    const m = matches[i];
    if (!m) return;
    m.classList.add("current");
    m.scrollIntoView({ block: "center", behavior: "smooth" });
  };

  const next = () => {
    if (!matches.length) return;
    cursor = (cursor + 1) % matches.length;
    focus(cursor);
    updateCount();
  };
  const prev = () => {
    if (!matches.length) return;
    cursor = (cursor - 1 + matches.length) % matches.length;
    focus(cursor);
    updateCount();
  };
  const updateCount = () => {
    if (!barEl) return;
    barEl.querySelector(".search-count").textContent = `${matches.length ? cursor + 1 : 0} / ${matches.length}`;
  };

  return { open, close };
})();

window.SEARCH = SEARCH;
