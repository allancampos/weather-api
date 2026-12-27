import { defineConfig, devices } from "@playwright/test";

/**
 * Browser tests of the whole application: the built web app, the real backend, PostgreSQL and Redis.
 * Only OpenWeather is replaced. The servers have ports of their own, so development can keep running.
 *
 * With WEB_IMAGE=atmos-web:local, Chromium and Firefox get the web app from that Docker image, so its
 * Nginx rules are tested too. This needs Linux, where a container can share the network of the host.
 */
const API_URL = "http://127.0.0.1:8100";
const HTTP_URL = "http://localhost:4180";
const HTTPS_URL = "https://localhost:4181";

const isCI = process.env.CI !== undefined;

const build = "npm run build";
const preview = "npm run preview -- --strictPort";
const image = process.env.WEB_IMAGE;
const settings = "-e PORT=4180 -e API_ADDRESS=127.0.0.1:8100 -e TRUSTED_PROXY=127.0.0.1";

export default defineConfig({
  testDir: "e2e",
  testIgnore: ["live.spec.ts", "stack.spec.ts"],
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
      command: image
        ? `docker run --rm --init --network host ${settings} ${image}`
        : `${build} && ${preview} --port 4180`,
      env: { API_URL },
      url: HTTP_URL,
      reuseExistingServer: !isCI,
      timeout: 120_000,
      // Killed at once, the command would leave its container running.
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    {
      name: "web-https",
      // Uses the build of the server above, if that one made it.
      command: `${image ? `${build} && ` : ""}${preview} --mode https --port 4181`,
      env: { API_URL },
      url: HTTPS_URL,
      ignoreHTTPSErrors: true,
      reuseExistingServer: !isCI,
    },
  ],
});
