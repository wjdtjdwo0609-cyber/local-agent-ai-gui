import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright 설정.
 * - webServer가 자동으로 uvicorn을 띄운다 (LOCALAGENT_E2E=1로 FakeLLMClient 강제)
 * - 스크립트 시작 시 .venv의 Python으로 서버 기동
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: { timeout: 5_000 },
  fullyParallel: false, // 공유 DB/상태이므로 직렬
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:8796",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    locale: "ko-KR",
  },
  projects: [
    { name: "chromium-desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "chromium-mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command:
      "LOCALAGENT_E2E=1 LOCALAGENT_PORT=8796 LOCALAGENT_DB=.e2e.db ./.venv/bin/python launcher.py --no-open",
    url: "http://127.0.0.1:8796/api/health",
    reuseExistingServer: !process.env.CI,
    timeout: 30_000,
    stdout: "pipe",
    stderr: "pipe",
  },
});
