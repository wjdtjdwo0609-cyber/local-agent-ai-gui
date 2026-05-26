// 통계 패널

const STATS = (() => {
  const turnEl = document.getElementById("stat-turn");
  const tiEl = document.getElementById("stat-tokens-in");
  const toEl = document.getElementById("stat-tokens-out");
  const elEl = document.getElementById("stat-elapsed");

  const MAX = 15;
  let state = { turn: 0, max: MAX, ti: 0, to: 0, ms: 0 };

  const formatTime = (ms) => {
    if (ms < 1000) return `${ms}ms`;
    if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`;
    const m = Math.floor(ms / 60_000);
    const s = Math.floor((ms % 60_000) / 1000);
    return `${m}m ${s}s`;
  };

  const render = () => {
    turnEl.textContent = `${state.turn} / ${state.max}`;
    tiEl.textContent = state.ti.toLocaleString();
    toEl.textContent = state.to.toLocaleString();
    elEl.textContent = formatTime(state.ms);
  };

  const reset = () => {
    state = { turn: 0, max: MAX, ti: 0, to: 0, ms: 0 };
    render();
  };

  const onTurnStart = (ev) => {
    state.turn = ev.turn;
    state.max = ev.max_turns;
    render();
  };

  const onMessageComplete = (ev) => {
    state.ti += ev.tokens_in || 0;
    state.to += ev.tokens_out || 0;
    state.ms += ev.elapsed_ms || 0;
    render();
  };

  const loadFromServer = async (sessionId) => {
    if (!sessionId) return reset();
    try {
      const d = await fetch(`/api/sessions/${sessionId}/stats`).then((r) => r.json());
      state.ti = d.tokens_in || 0;
      state.to = d.tokens_out || 0;
      state.ms = d.elapsed_ms || 0;
      state.turn = 0;
      render();
    } catch {
      reset();
    }
  };

  render();
  return { onTurnStart, onMessageComplete, reset, loadFromServer };
})();

window.STATS = STATS;
