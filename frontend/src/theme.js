// 테마 + 로케일 토글 — settings 모달의 appearance 탭과 연동

const THEME = (() => {
  const LS_THEME = "localagent.theme";
  const LS_LOCALE_KEY = "localagent.locale";

  const THEMES = ["system", "dark", "light"];
  let current = localStorage.getItem(LS_THEME) || "system";

  const apply = (theme) => {
    if (!THEMES.includes(theme)) theme = "system";
    current = theme;
    localStorage.setItem(LS_THEME, theme);
    if (theme === "system") {
      document.documentElement.removeAttribute("data-theme");
    } else {
      document.documentElement.setAttribute("data-theme", theme);
    }
    document.dispatchEvent(new CustomEvent("theme:change", { detail: { theme } }));
  };

  apply(current);

  const bindInputs = () => {
    const modal = document.getElementById("settings-modal");
    if (!modal) return;

    modal.querySelectorAll('input[name="theme"]').forEach((input) => {
      input.checked = input.value === current;
      input.onchange = () => apply(input.value);
    });
    const initialLocale = (window.I18N && I18N.get && I18N.get()) || "ko";
    modal.querySelectorAll('input[name="locale"]').forEach((input) => {
      input.checked = input.value === initialLocale;
      input.onchange = () => {
        if (window.I18N) I18N.set(input.value);
      };
    });

    // 알림 토글
    if (window.NOTIFY) {
      const sndEl = modal.querySelector("#notify-sound");
      const osEl = modal.querySelector("#notify-os");
      if (sndEl) {
        sndEl.checked = NOTIFY.getSoundEnabled();
        sndEl.onchange = () => NOTIFY.setSoundEnabled(sndEl.checked);
      }
      if (osEl) {
        osEl.checked = NOTIFY.getOsEnabled();
        osEl.onchange = async () => {
          if (osEl.checked) {
            const ok = await NOTIFY.requestOsPermission();
            if (!ok) {
              osEl.checked = false;
              TOAST.warn("브라우저 알림 권한이 거부되었습니다");
              return;
            }
          }
          NOTIFY.setOsEnabled(osEl.checked);
        };
      }
    }

    // 도움말 버튼
    const scBtn = modal.querySelector("#btn-show-shortcuts");
    if (scBtn) scBtn.onclick = () => window.SHORTCUTS_HELP?.show();
    const tourBtn = modal.querySelector("#btn-restart-tour");
    if (tourBtn) {
      tourBtn.onclick = () => {
        window.WIZARD?.reset();
        window.COACH?.reset?.();
        location.reload();
      };
    }
  };

  // 설정 모달이 열릴 때마다 바인딩 갱신
  const btnOpen = document.getElementById("btn-settings");
  if (btnOpen) {
    const orig = btnOpen.onclick;
    btnOpen.addEventListener("click", () => setTimeout(bindInputs, 40));
  }
  document.addEventListener("DOMContentLoaded", bindInputs);

  return { apply, get: () => current };
})();

window.THEME = THEME;
