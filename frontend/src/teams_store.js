// 팀 프리셋 메모리 스토어 — WS hello/REST 응답을 저장하고 조회 제공

const TEAMS_STORE = (() => {
  let teams = []; // 요약 객체 배열 (id/name/description/agents[...])
  const listeners = [];

  const set = (t) => {
    teams = Array.isArray(t) ? t : [];
    listeners.forEach((fn) => {
      try { fn(teams); } catch {}
    });
  };

  const list = () => [...teams];

  const get = (id) => teams.find((t) => t.id === id) || null;

  const onChange = (fn) => {
    listeners.push(fn);
    return () => {
      const i = listeners.indexOf(fn);
      if (i >= 0) listeners.splice(i, 1);
    };
  };

  // 필요 시 서버에서 상세 재조회 (model/prompt까지 포함)
  const fetchDetail = async (id) => {
    try {
      return await fetch(`/api/teams/${encodeURIComponent(id)}`).then((r) => r.json());
    } catch {
      return null;
    }
  };

  // 초기 로드 (WS hello 전에도 동작하게)
  const refresh = async () => {
    try {
      const data = await fetch("/api/teams").then((r) => r.json());
      set(data);
      return data;
    } catch {
      return teams;
    }
  };

  return { set, list, get, onChange, fetchDetail, refresh };
})();

window.TEAMS_STORE = TEAMS_STORE;
