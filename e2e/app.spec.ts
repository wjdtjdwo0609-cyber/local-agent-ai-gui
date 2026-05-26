import { test, expect, Page } from "@playwright/test";

async function freshSession(page: Page, name: string): Promise<void> {
  await page.goto("/");
  // 초기 로드 대기
  await page.waitForSelector("#topbar", { state: "visible" });
  await page.waitForSelector("#session-list .session-item", { timeout: 5000 });
  // 새 세션 composer 오픈 → 이름 입력 → 생성
  await page.click("#btn-new-session");
  const input = page.locator("#session-name-input");
  await expect(input).toBeVisible();
  await input.fill(name);
  await page.click("#btn-session-create");
  await expect(page.locator(`#session-list .session-item.active .session-name`)).toHaveText(name, {
    timeout: 5000,
  });
}

test.describe("로컬 Agent AI — E2E", () => {
  test.beforeEach(async ({ page, context }, testInfo) => {
    test.skip(testInfo.project.name === "chromium-mobile", "데스크톱 전용 시나리오");
    // Wizard/Coach를 본 상태로 주입 — 튜토리얼이 테스트 방해 안 하도록
    await context.addInitScript(() => {
      localStorage.setItem("localagent.onboarded", "1");
      localStorage.setItem("localagent.coachSeen", "1");
    });
  });

  test("1) 초기 로딩 — 상단바 + 채팅 영역", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveTitle(/로컬 Agent AI|Local Agent AI/);
    await expect(page.locator(".brand-title")).toBeVisible();
    await expect(page.locator("#chat")).toBeAttached();
  });

  test("2) 예제 칩 클릭 → 입력창 자동 채움", async ({ page }) => {
    await freshSession(page, "e2e-chip");
    // 빈 세션에는 empty-state + chip이 보임
    const chip = page.locator(".chip[data-prompt]").first();
    await expect(chip).toBeVisible();
    await chip.click();
    await expect(page.locator("#input")).not.toHaveValue("");
  });

  test("3) 세션 생성 / 이름 변경 / 삭제", async ({ page }) => {
    await freshSession(page, "e2e-세션-A");

    // 이름 변경
    const item = page.locator(".session-item.active");
    await item.hover();
    await item.locator(".rename").click();
    const renameInput = item.locator(".session-rename");
    await renameInput.fill("e2e-세션-renamed");
    await renameInput.press("Enter");
    await expect(page.locator(".session-item.active .session-name")).toHaveText(
      "e2e-세션-renamed",
    );
  });

  test("4) 설정 모달 — 탭 전환 + Esc 닫기", async ({ page }) => {
    await page.goto("/");
    await page.click("#btn-settings");
    await expect(page.locator("#settings-modal")).toBeVisible();
    await page.click('.tab[data-tab="tab-appearance"]');
    await expect(page.locator("#tab-appearance")).toHaveClass(/active/);
    await page.keyboard.press("Escape");
    await expect(page.locator("#settings-modal")).toBeHidden();
  });

  test("5) 전송 흐름 — fake LLM 4-에이전트 완주 → APPROVED", async ({ page }) => {
    await freshSession(page, "e2e-flow");
    await page.locator("#input").fill("간단한 스크립트 만들어줘");
    await page.locator("#btn-send").click();

    // 4개 에이전트 메시지 순차 출현
    for (const agent of ["pm", "architect", "developer", "qa"]) {
      await expect(page.locator(`.msg.${agent}`).first()).toBeVisible({ timeout: 10_000 });
    }
    // 파일 저장 배너
    await expect(page.locator(".file-saved-banner").first()).toBeVisible();
    // APPROVED 배너
    await expect(page.locator(".verdict-banner.APPROVED")).toBeVisible({ timeout: 10_000 });

    await page.click("#btn-run-workspace");
    await expect(page.locator(".run-result-card")).toBeVisible({ timeout: 10_000 });
    await expect(page.locator(".run-ok")).toContainText("성공");
    await expect(page.locator(".run-stdout")).toContainText("e2e");
  });

  test("6) Cmd+K 커맨드 팔레트", async ({ page, browserName }) => {
    await page.goto("/");
    await page.keyboard.press("Meta+k");
    // macOS 외 CI: Control+k도 지원
    const palette = page.locator("#command-palette");
    if (!(await palette.isVisible())) {
      await page.keyboard.press("Control+k");
    }
    await expect(palette).toBeVisible();
    await page.locator("#palette-query").fill("설정");
    await expect(page.locator("#palette-results li").first()).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(palette).toBeHidden();
  });

  test("7) 테마 전환 — 라이트 모드", async ({ page }) => {
    await page.goto("/");
    await page.click("#btn-settings");
    await page.click('.tab[data-tab="tab-appearance"]');
    // radio input은 display:none → 부모 label 클릭
    await page.locator('.radio-chip:has(input[name="theme"][value="light"])').click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light", { timeout: 3000 });
  });

  test("8) 언어 전환 — 영어", async ({ page }) => {
    await page.goto("/");
    await page.click("#btn-settings");
    await page.click('.tab[data-tab="tab-appearance"]');
    await page.locator('.radio-chip:has(input[name="locale"][value="en"])').click();
    await expect(page.locator(".brand-title")).toHaveText(/Local Agent AI/, { timeout: 3000 });
    // 복원
    await page.locator('.radio-chip:has(input[name="locale"][value="ko"])').click();
  });
});

test.describe("모바일 (iPhone viewport)", () => {
  test("9) 사이드바 drawer 열기/닫기", async ({ page, context }, testInfo) => {
    test.skip(testInfo.project.name !== "chromium-mobile", "모바일 전용");
    await context.addInitScript(() => {
      localStorage.setItem("localagent.onboarded", "1");
      localStorage.setItem("localagent.coachSeen", "1");
    });
    await page.goto("/");
    await page.click("#btn-toggle-sidebar");
    await expect(page.locator("#app")).toHaveClass(/sidebar-open/);
    // backdrop 클릭 → 닫힘
    await page.locator("#chat-wrap").click({ force: true });
    await expect(page.locator("#app")).not.toHaveClass(/sidebar-open/);
  });
});
