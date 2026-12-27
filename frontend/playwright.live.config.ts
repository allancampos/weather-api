import { defineConfig, devices } from "@playwright/test";

/**
 * A check by hand against the real OpenWeather, with your own key. It tests the servers you started
 * yourself, uses about 25 of the 50 calls a minute, and creates no account.
 */
export default defineConfig({
  testDir: "e2e",
  testMatch: "live.spec.ts",
  workers: 1,
  reporter: "list",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: process.env.APP_URL ?? "http://localhost:5173",
    ignoreHTTPSErrors: true,
    trace: "retain-on-failure",
  },
});
