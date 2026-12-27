/** What the browser tests share. */
import { randomInt, randomUUID } from "node:crypto";

import { test as base, expect, type APIRequestContext, type Page } from "@playwright/test";

export { expect };

const BACKEND = "http://127.0.0.1:8100";

export const PASSWORD = "correct horse battery";

/** Two of the places in backend/tests/e2e/world.py. */
export const DUBLIN_PATH = "/weather/53.3498/-6.2603";
export const OHIO_PATH = "/weather/40.0992/-83.1141";

export const test = base.extend<{ failOnCrash: undefined }>({
  // Each test is a visitor with an address of its own, so the real limits per visitor still apply.
  // eslint-disable-next-line no-empty-pattern
  extraHTTPHeaders: async ({}, use) => {
    const part = () => randomInt(1, 255);
    await use({ "X-Forwarded-For": `10.${part()}.${part()}.${part()}` });
  },
  failOnCrash: [
    async ({ page }, use) => {
      const crashes: Error[] = [];
      page.on("pageerror", (error) => crashes.push(error));
      // Something the security policy in nginx/web-headers.conf does not allow.
      page.on("console", (message) => {
        if (/content.security.policy/i.test(message.text()))
          crashes.push(new Error(message.text()));
      });
      await use(undefined);
      expect(crashes, "errors that nothing caught").toEqual([]);
    },
    { auto: true },
  ],
});

export const newEmail = () => `${randomUUID()}@example.com`;

type AccountPage = "Log in" | "Create account";

/** Both forms have the same fields, so wait for the right page before typing. */
export async function submitAccount(
  page: Page,
  title: AccountPage,
  email: string,
  password = PASSWORD,
) {
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: title }).click();
}

/** Creates an account through the page and ends on the dashboard. */
export async function register(page: Page, email = newEmail()): Promise<string> {
  await page.goto("/register");
  await submitAccount(page, "Create account", email);
  await expect(page).toHaveURL("/dashboard");
  return email;
}

export async function search(page: Page, text: string) {
  await page.getByRole("searchbox", { name: "Search for a city" }).fill(text);
  await page.getByRole("button", { name: "Search", exact: true }).click();
}

export async function setOutage(request: APIRequestContext, latitude: number, isDown: boolean) {
  const reply = await request.put(`${BACKEND}/e2e/outage`, {
    params: { latitude, is_down: isDown },
  });
  expect(reply.ok()).toBe(true);
}

/** The big panel with the weather now. */
export const weatherNow = (page: Page, city: string) =>
  page.getByRole("region", { name: `Weather now in ${city}` });
