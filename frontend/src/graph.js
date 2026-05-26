// SVG 팀 관계도 — 팀 주입형, 프리셋마다 ORDER/DISPLAY/feedback_edge 동적

const GRAPH = (() => {
  const svg = document.getElementById("team-graph");
  if (!svg) return null;

  const W = 720, H = 140;
  const NODE_W = 140, NODE_H = 66;

  let ORDER = [];                 // 현재 팀의 agent id 목록
  let DISPLAY = {};               // id → {label, emoji, color}
  let feedbackEdge = null;        // [from_id, to_id] 또는 null
  let nodes = {};

  const xForIdx = (i) => {
    const gap = (W - ORDER.length * NODE_W) / (ORDER.length + 1);
    return gap + i * (NODE_W + gap);
  };
  const yNode = (H - NODE_H) / 2;

  const svgNS = "http://www.w3.org/2000/svg";

  const rebuild = () => {
    svg.innerHTML = `
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor" />
        </marker>
      </defs>
    `;
    nodes = {};
    if (!ORDER.length) return;

    // 정방향 edges
    for (let i = 0; i < ORDER.length - 1; i++) {
      const x1 = xForIdx(i) + NODE_W;
      const x2 = xForIdx(i + 1);
      const y = H / 2;
      const edge = document.createElementNS(svgNS, "path");
      edge.setAttribute("class", `graph-edge edge-${ORDER[i]}-${ORDER[i + 1]}`);
      edge.setAttribute("d", `M ${x1 + 2} ${y} L ${x2 - 4} ${y}`);
      edge.setAttribute("marker-end", "url(#arrow)");
      svg.appendChild(edge);
    }

    // 피드백 edge (옵션)
    if (feedbackEdge) {
      const [fromId, toId] = feedbackEdge;
      const fi = ORDER.indexOf(fromId);
      const ti = ORDER.indexOf(toId);
      if (fi >= 0 && ti >= 0) {
        const fromX = xForIdx(fi) + NODE_W / 2;
        const toX = xForIdx(ti) + NODE_W / 2;
        const loop = document.createElementNS(svgNS, "path");
        loop.setAttribute("class", `graph-edge edge-${fromId}-${toId}`);
        loop.setAttribute("stroke-dasharray", "3 4");
        loop.setAttribute(
          "d",
          `M ${fromX} ${yNode + NODE_H + 2} Q ${(fromX + toX) / 2} ${H + 8} ${toX} ${yNode + NODE_H + 2}`,
        );
        loop.setAttribute("marker-end", "url(#arrow)");
        svg.appendChild(loop);
      }
    }

    // 노드
    ORDER.forEach((name, i) => {
      const info = DISPLAY[name] || { label: name, emoji: "🤖", color: "#7aa2ff" };
      const g = document.createElementNS(svgNS, "g");
      g.setAttribute("class", `graph-node node-${name}`);
      g.setAttribute("data-agent", name);

      const rect = document.createElementNS(svgNS, "rect");
      rect.setAttribute("class", "graph-node-bg");
      rect.setAttribute("x", xForIdx(i));
      rect.setAttribute("y", yNode);
      rect.setAttribute("width", NODE_W);
      rect.setAttribute("height", NODE_H);
      rect.setAttribute("rx", "10");
      // 색상 힌트 — 그라데이션은 CSS로, stroke에 에이전트 color 섞음
      rect.setAttribute("style", `--agent-color: ${info.color};`);
      g.appendChild(rect);

      const emoji = document.createElementNS(svgNS, "text");
      emoji.setAttribute("class", "graph-emoji");
      emoji.setAttribute("x", xForIdx(i) + 24);
      emoji.setAttribute("y", yNode + NODE_H / 2);
      emoji.textContent = info.emoji;
      g.appendChild(emoji);

      const label = document.createElementNS(svgNS, "text");
      label.setAttribute("class", "graph-label");
      label.setAttribute("x", xForIdx(i) + NODE_W / 2 + 10);
      label.setAttribute("y", yNode + NODE_H / 2 - 8);
      label.textContent = info.label;
      g.appendChild(label);

      const model = document.createElementNS(svgNS, "text");
      model.setAttribute("class", "graph-sub");
      model.setAttribute("x", xForIdx(i) + NODE_W / 2 + 10);
      model.setAttribute("y", yNode + NODE_H / 2 + 10);
      model.textContent = "—";
      g.appendChild(model);

      svg.appendChild(g);
      nodes[name] = { g, label, model, rect };
    });
  };

  const setTeam = (team) => {
    if (!team || !team.agents) return;
    ORDER = team.agents.map((a) => a.id);
    DISPLAY = Object.fromEntries(
      team.agents.map((a) => [a.id, { label: a.display, emoji: a.emoji, color: a.color }]),
    );
    feedbackEdge = team.feedback_edge || null;
    rebuild();
  };

  // 기본 팀 (dev)로 초기 렌더 — setTeam 호출 전까지 안전
  setTeam({
    agents: [
      { id: "pm", display: "PM", emoji: "🧭", color: "#7fc8ff" },
      { id: "architect", display: "Architect", emoji: "🏗️", color: "#b084ff" },
      { id: "developer", display: "Developer", emoji: "💻", color: "#56d364" },
      { id: "qa", display: "QA", emoji: "🔍", color: "#f5bf6c" },
    ],
    feedback_edge: ["qa", "developer"],
  });

  const setState = (name, state) => {
    const n = nodes[name];
    if (!n) return;
    n.g.classList.remove("thinking", "done", "rejected");
    if (state) n.g.classList.add(state);
  };

  const shortenModel = (model) => {
    if (!model) return "—";
    let s = model.replace(/^[^/]+\//, "");
    s = s.replace(/-it-([0-9]+bit)/, "-$1");
    s = s.replace(/-Instruct\b/gi, "");
    s = s.replace(/-Distill/gi, "");
    s = s.replace(/^DeepSeek-R1-Llama-/i, "dsr1-");
    s = s.replace(/^DeepSeek-R1-/i, "dsr1-");
    s = s.replace(/-Llama-/gi, "-");
    if (s.length > 18) s = s.slice(0, 8) + "…" + s.slice(-8);
    return s.toLowerCase();
  };

  const setModel = (name, model) => {
    const n = nodes[name];
    if (!n) return;
    n.model.textContent = shortenModel(model);
    n.model.setAttribute("textLength", String(NODE_W - 36));
    n.model.setAttribute("lengthAdjust", "spacingAndGlyphs");
    const old = n.g.querySelector("title");
    if (old) old.remove();
    n.g.setAttribute("data-model", model);
  };

  const highlightEdge = (from, to, active) => {
    const edge = svg.querySelector(`.edge-${from}-${to}`);
    if (edge) edge.classList.toggle("active", active);
  };

  const reset = () => {
    ORDER.forEach((n) => setState(n, null));
    svg.querySelectorAll(".graph-edge.active").forEach((e) => e.classList.remove("active"));
  };

  return {
    setTeam,
    setState,
    setModel,
    highlightEdge,
    reset,
    get ORDER() { return ORDER; },
    get DISPLAY() { return DISPLAY; },
  };
})();

window.GRAPH = GRAPH;
