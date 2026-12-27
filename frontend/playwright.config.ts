import { defineConfig, devices } from "@playwright/test";

/**
 * Browser tests of the whole application: the built web app, the real backend, PostgreSQL and Redis.
 * Only OpenWeather is replaced. The servers have ports of their own, so development can keep running.
 */
const API_URL = "http://127.0.0.1:8100";
const HTTP_URL = "http://localhost:4180";
const HTTPS_URL = "https://localhost:4181";

const isCI = process.env.CI !== undefined;

export default defineConfig({
  testDir: "e2e",
  testIgnore: "live.spec.ts",
  fullyParallel: true,
  forbidOnly: isCI,
  // A test that passes at the second attempt is reported as flaky, not as passed.
  retries: isCI ? 1 : 0,
  reporter: isCI ? [["github"], ["html", { open: "never" }]] : "list",
  use: { trace: "retain-on-failure", ignoreHTTPSErrors: true },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"], baseURL: HTTP_URL } },
    { name: "firefox", use: { ...devices["Desktop Firefox"], baseURL: HTTP_URL } },
    // The engine of Safari, which accepts a Secure cookie over https only.
    { name: "webkit", use: { ...devices["Desktop Safari"], baseURL: HTTPS_URL } },
  ],
  webServer: [
    {
      name: "backend",
      command: "uv run python -m tests.e2e.server",
      cwd: "../backend",
      url: `${API_URL}/api/v1/health`,
      reuseExistingServer: !isCI,
      gracefulShutdown: { signal: "SIGINT", timeout: 5000 },
    },
    {
      name: "web",
      command: "npm run build && npm run preview -- --port 4180 --strictPort",
      env: { API_URL },
      url: HTTP_URL,
      reuseExistingServer: !isCI,
      timeout: 120_000,
    },
    {
      name: "web-https",
      command: "npm run preview -- --mode https --port 4181 --strictPort",
      env: { API_URL },
      url: HTTPS_URL,
      ignoreHTTPSErrors: true,
      reuseExistingServer: !isCI,
    },
  ],
});
