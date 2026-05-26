// 완료 알림 3종 — 탭 타이틀, OS 알림, Web Audio chime
// 설정: localStorage.notify.{sound, osNotify} (0/1)

const NOTIFY = (() => {
  const BASE_TITLE = "로컬 Agent AI";
  const LS = {
    sound: "localagent.notify.sound",
    osNotify: "localagent.notify.os",
  };

  let titleInterval = null;
  let faviconLinks = null;

  const getPref = (key, defaultVal = true) => {
    const v = localStorage.getItem(key);
    return v === null ? defaultVal : v === "1";
  };
  const setPref = (key, val) => localStorage.setItem(key, val ? "1" : "0");

  // --- 탭 타이틀 ---
  const setTitle = (text) => {
    document.title = text ? `${text} — ${BASE_TITLE}` : BASE_TITLE;
  };
  const pulse = (base) => {
    clearInterval(titleInterval);
    let flipped = false;
    titleInterval = setInterval(() => {
      flipped = !flipped;
      document.title = flipped ? `⚡ ${base} — ${BASE_TITLE}` : `${base} — ${BASE_TITLE}`;
    }, 1600);
  };
  const stopPulse = () => {
    clearInterval(titleInterval);
    titleInterval = null;
  };
  const setRunning = (turn, maxTurns) => {
    pulse(`${turn}/${maxTurns} 실행 중`);
  };
  const setIdle = () => {
    stopPulse();
    setTitle("");
  };
  const setCompleted = (approved = true) => {
    stopPulse();
    const mark = approved ? "✓" : "✗";
    setTitle(`${mark} 완료`);
    // 사용자가 탭 포커스 돌아오면 title 리셋
    const handler = () => {
      if (!document.hidden) {
        setIdle();
        document.removeEventListener("visibilitychange", handler);
      }
    };
    document.addEventListener("visibilitychange", handler);
  };

  // --- OS 알림 ---
  let permissionAsked = false;
  const ensurePermission = async () => {
    if (!("Notification" in window)) return false;
    if (Notification.permission === "granted") return true;
    if (Notification.permission === "denied") return false;
    if (permissionAsked) return false;
    permissionAsked = true;
    const res = await Notification.requestPermission();
    return res === "granted";
  };
  const osNotify = async (title, body, { icon = "/src/favicon.png" } = {}) => {
    if (!getPref(LS.osNotify, true)) return;
    if (!document.hidden) return; // 탭 활성 시엔 스킵 (방해 방지)
    const ok = await ensurePermission();
    if (!ok) return;
    try {
      const n = new Notification(title, { body, icon, silent: !getPref(LS.sound, true) });
      n.onclick = () => {
        window.focus();
        n.close();
      };
    } catch {}
  };

  // --- 사운드 (Web Audio, 파일 의존성 제로) ---
  let audioCtx = null;
  const ctx = () => {
    if (!audioCtx) {
      try {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      } catch {
        audioCtx = null;
      }
    }
    return audioCtx;
  };
  const tone = (freqs, duration = 0.35, gain = 0.12) => {
    if (!getPref(LS.sound, true)) return;
    const ac = ctx();
    if (!ac) return;
    const now = ac.currentTime;
    freqs.forEach((f, i) => {
      const osc = ac.createOscillator();
      const g = ac.createGain();
      osc.type = "sine";
      osc.frequency.value = f;
      g.gain.setValueAtTime(0, now + i * 0.08);
      g.gain.linearRampToValueAtTime(gain, now + i * 0.08 + 0.02);
      g.gain.exponentialRampToValueAtTime(0.001, now + i * 0.08 + duration);
      osc.connect(g);
      g.connect(ac.destination);
      osc.start(now + i * 0.08);
      osc.stop(now + i * 0.08 + duration);
    });
  };
  const chimes = {
    approved: () => tone([523.25, 659.25, 783.99], 0.45, 0.14), // C-E-G 상승
    rejected: () => tone([440, 329.63], 0.4, 0.12), // A-E 하강
    error: () => tone([220, 207.65], 0.35, 0.1),
    autofix: () => tone([659.25], 0.15, 0.08),
  };

  // --- 이벤트 훅 (app.js에서 호출) ---
  const onRunStarted = (turn = 1, max = 15) => setRunning(turn, max);
  const onTurnStart = (ev) => setRunning(ev.turn, ev.max_turns);
  const onVerdict = (result) => {
    if (result === "APPROVED") chimes.approved();
    else chimes.rejected();
  };
  const onWorkComplete = async (status) => {
    stopPulse();
    const map = {
      approved: ["✅ 작업 완료", "QA가 승인했습니다."],
      rejected: ["❌ 거부됨", "자동 수정이 실패했습니다."],
      max_turns: ["⚠️ 최대 턴 도달", "에이전트 루프가 한계에 도달했습니다."],
      max_fixes: ["⚠️ 자동 수정 한계", "3회 시도 후 종료."],
      cancelled: ["🛑 취소됨", "사용자가 중단했습니다."],
    };
    const [title, body] = map[status] || [status, ""];
    setCompleted(status === "approved");
    await osNotify(title, body);
    if (status === "approved") chimes.approved();
    else if (status === "rejected" || status === "max_fixes") chimes.rejected();
    else chimes.error();
  };
  const onAutoFix = () => chimes.autofix();
  const onError = (msg) => {
    chimes.error();
    osNotify("⚠️ 오류", msg);
    setIdle();
  };

  // 설정 UI가 접근할 수 있게 pref getter/setter 노출
  const getSoundEnabled = () => getPref(LS.sound, true);
  const setSoundEnabled = (v) => setPref(LS.sound, v);
  const getOsEnabled = () => getPref(LS.osNotify, true);
  const setOsEnabled = (v) => setPref(LS.osNotify, v);
  const requestOsPermission = ensurePermission;

  return {
    onRunStarted,
    onTurnStart,
    onVerdict,
    onWorkComplete,
    onAutoFix,
    onError,
    setIdle,
    getSoundEnabled,
    setSoundEnabled,
    getOsEnabled,
    setOsEnabled,
    requestOsPermission,
  };
})();

window.NOTIFY = NOTIFY;
