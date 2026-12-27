import { defineConfig, devices } from "@playwright/test";

/**
 * Checks the containers of docker-compose.yml, after `docker compose up -d --build --wait`. It asks
 * for no weather, so it needs no real key. It leaves one account behind in the database.
 */
export default defineConfig({
  testDir: "e2e",
  testMatch: "stack.spec.ts",
  workers: 1,
  reporter: process.env.CI === undefined ? "list" : "github",
  use: {
    ...devices["Desktop Chrome"],
    baseURL: process.env.APP_URL ?? "http://localhost:8080",
    ignoreHTTPSErrors: true,
    trace: "retain-on-failure",
  },
});
