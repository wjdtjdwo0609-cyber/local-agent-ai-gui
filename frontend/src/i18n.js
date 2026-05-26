// 간단한 i18n — ko/en, localStorage persist, data-i18n 일괄 치환

const I18N = (() => {
  const DICT = {
    ko: {
      "app.title": "로컬 Agent AI",
      "app.sub": "PM · Architect · Developer · QA",
      "nav.sessions": "세션",
      "nav.new_session": "새 세션",
      "nav.cancel": "취소",
      "nav.create": "생성",
      "toolbar.quick": "빠른 실행",
      "toolbar.settings": "설정",
      "toolbar.files": "파일·통계 패널",
      "toolbar.sidebar": "사이드바",
      "empty.title": "무엇을 만들까요?",
      "empty.desc": "PM이 요청을 받고 Architect → Developer → QA로 이어지는 4-에이전트 협업이 자동으로 실행됩니다.",
      "empty.sc.quick": "빠른 실행",
      "empty.sc.send": "전송",
      "empty.sc.cancel": "중단/닫기",
      "composer.placeholder": "요청을 입력하세요…  (⌘+Enter 전송)",
      "composer.chars": "글자",
      "composer.send": "전송",
      "composer.cancel": "중단",
      "card.workspace": "워크스페이스",
      "card.stats": "통계",
      "stats.turn": "턴",
      "stats.tokens_in": "입력 토큰",
      "stats.tokens_out": "출력 토큰",
      "stats.elapsed": "소요",
      "stats.cost": "비용",
      "stats.local_free": "0 KRW",
      "status.connecting": "연결 중",
      "status.connected": "연결됨",
      "status.waiting": "대기",
      "status.running": "⚡ 실행 중",
      "status.disconnected": "끊김 · 재연결 중",
      "settings.title": "설정",
      "settings.models": "모델 매핑",
      "settings.prompts": "커스텀 프롬프트",
      "settings.backends": "백엔드 상태",
      "settings.appearance": "모양",
      "settings.theme": "테마",
      "settings.theme.system": "시스템",
      "settings.theme.dark": "🌙 다크",
      "settings.theme.light": "☀️ 라이트",
      "settings.locale": "언어 · Language",
      "settings.appearance.hint": "테마와 언어를 선택하세요. 설정은 즉시 반영되고 로컬에 저장됩니다.",
      "settings.prompts.hint": "에이전트별 시스템 프롬프트를 덮어쓸 수 있습니다. 비워두고 저장하면 기본값 복원.",
      "settings.recheck": "🔄 다시 확인",
      "settings.save": "저장",
      "settings.saved": "✓ 저장됨",
      "settings.reset_default": "기본값",
      "settings.reset_prompt": "기본값 복원",
      "session.rename_prompt": "이름 변경",
      "session.delete_prompt": "삭제",
      "session.delete_confirm": "세션을 삭제할까요?",
      "file.copy": "복사",
      "toast.copied": "복사됨",
    },
    en: {
      "app.title": "Local Agent AI",
      "app.sub": "PM · Architect · Developer · QA",
      "nav.sessions": "Sessions",
      "nav.new_session": "New session",
      "nav.cancel": "Cancel",
      "nav.create": "Create",
      "toolbar.quick": "Quick run",
      "toolbar.settings": "Settings",
      "toolbar.files": "Files & stats",
      "toolbar.sidebar": "Sidebar",
      "empty.title": "What shall we build?",
      "empty.desc": "PM receives your request and automatically hands off to Architect → Developer → QA in a 4-agent pipeline.",
      "empty.sc.quick": "Quick run",
      "empty.sc.send": "Send",
      "empty.sc.cancel": "Cancel/Close",
      "composer.placeholder": "Enter your request…  (⌘+Enter to send)",
      "composer.chars": "chars",
      "composer.send": "Send",
      "composer.cancel": "Stop",
      "card.workspace": "Workspace",
      "card.stats": "Stats",
      "stats.turn": "Turn",
      "stats.tokens_in": "Tokens in",
      "stats.tokens_out": "Tokens out",
      "stats.elapsed": "Elapsed",
      "stats.cost": "Cost",
      "stats.local_free": "Free (local)",
      "status.connecting": "Connecting",
      "status.connected": "Connected",
      "status.waiting": "Idle",
      "status.running": "⚡ Running",
      "status.disconnected": "Disconnected · reconnecting",
      "settings.title": "Settings",
      "settings.models": "Model mapping",
      "settings.prompts": "Custom prompts",
      "settings.backends": "Backend status",
      "settings.appearance": "Appearance",
      "settings.theme": "Theme",
      "settings.theme.system": "System",
      "settings.theme.dark": "🌙 Dark",
      "settings.theme.light": "☀️ Light",
      "settings.locale": "Language",
      "settings.appearance.hint": "Pick theme and language. Changes apply instantly and persist locally.",
      "settings.prompts.hint": "Override the system prompt for each agent. Save empty to restore defaults.",
      "settings.recheck": "🔄 Re-check",
      "settings.save": "Save",
      "settings.saved": "✓ Saved",
      "settings.reset_default": "Default",
      "settings.reset_prompt": "Restore default",
      "session.rename_prompt": "Rename",
      "session.delete_prompt": "Delete",
      "session.delete_confirm": "Delete this session?",
      "file.copy": "Copy",
      "toast.copied": "Copied",
    },
  };

  const LS_KEY = "localagent.locale";
  let current = "ko";

  const resolveInitial = () => {
    const saved = localStorage.getItem(LS_KEY);
    if (saved === "ko" || saved === "en") return saved;
    const nav = (navigator.language || "").toLowerCase();
    return nav.startsWith("ko") ? "ko" : "en";
  };

  const T = (key) => (DICT[current] && DICT[current][key]) ?? key;

  const applyDom = (root = document) => {
    root.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.dataset.i18n;
      const translated = T(key);
      if (el.dataset.i18nAttr) {
        el.setAttribute(el.dataset.i18nAttr, translated);
      } else {
        el.textContent = translated;
      }
    });
    root.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.setAttribute("title", T(el.dataset.i18nTitle));
    });
    root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", T(el.dataset.i18nPlaceholder));
    });
    root.querySelectorAll("[data-i18n-aria-label]").forEach((el) => {
      el.setAttribute("aria-label", T(el.dataset.i18nAriaLabel));
    });
  };

  const set = (locale) => {
    if (!DICT[locale]) return;
    current = locale;
    localStorage.setItem(LS_KEY, locale);
    document.documentElement.lang = locale;
    applyDom();
    document.dispatchEvent(new CustomEvent("i18n:change", { detail: { locale } }));
  };

  const get = () => current;

  // 초기화
  current = resolveInitial();
  document.documentElement.lang = current;
  document.addEventListener("DOMContentLoaded", () => applyDom());

  return { T, set, get, applyDom };
})();

window.I18N = I18N;
