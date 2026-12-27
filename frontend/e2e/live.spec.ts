/**
 * Run by hand with `npm run e2e:live`, never in CI: it needs the real OpenWeather and a real key.
 *
 * The other tests use replies that we wrote ourselves from the documentation. This file checks that
 * the real ones are the same, so it looks at whether things arrive and are plausible, not at values.
 */
import { expect, test, type Page } from "@playwright/test";

import { DUBLIN_PATH, OHIO_PATH, search, weatherNow } from "./app";

test("the landing page has real weather for its five cities", async ({ page }) => {
  await page.goto("/");
  const cities = page.getByRole("region", { name: "Five cities at this moment" });
  await expect(cities.getByText(/^−?\d+°$/)).toHaveCount(5);
});

test("a search finds both the Irish and an American Dublin", async ({ page }) => {
  await page.goto("/");
  await search(page, "Dublin");
  const results = page.getByRole("search");
  await expect(results.getByRole("link", { name: /Ireland/ }).first()).toBeVisible();
  await expect(results.getByRole("link", { name: /United States/ }).first()).toBeVisible();
});

test("text that is no city finds nothing, without an error", async ({ page }) => {
  await page.goto("/");
  await search(page, "%%% ???");
  await expect(page.getByText("No city called")).toBeVisible();
});

test("one city has a plausible temperature in both units", async ({ page }) => {
  await page.goto(DUBLIN_PATH);
  await expectWholePage(page);
  const celsius = await temperature(page, "Celsius");
  await page.getByText("°F").click();
  const fahrenheit = await temperature(page, "Fahrenheit");

  expect(celsius).toBeGreaterThan(-20);
  expect(celsius).toBeLessThan(40);
  // Both are rounded, and the two can be measured a few minutes apart.
  expect(Math.abs(fahrenheit - (celsius * 1.8 + 32))).toBeLessThan(5);
});

for (const [place, path] of [
  ["another time zone", OHIO_PATH],
  ["the far north, where the sun may not rise or set", "/weather/78.2232/15.6267"],
  ["the southern hemisphere", "/weather/-33.8698/151.2083"],
] as const) {
  test(`every part of the page works for ${place}`, async ({ page }) => {
    await page.goto(path);
    await expectWholePage(page);
  });
}

async function expectWholePage(page: Page) {
  await expect(weatherNow(page, "")).toBeVisible();
  await expect(page.getByRole("button", { name: /High/ })).toHaveCount(5);
  await expect(page.getByText(/^\d{3,4} hPa$/)).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
}

async function temperature(page: Page, unit: "Celsius" | "Fahrenheit"): Promise<number> {
  const shown = weatherNow(page, "").getByText(new RegExp(`^−?\\d+°${unit}$`));
  const text = await shown.innerText();
  return Number.parseInt(text.replace("−", "-"), 10);
}
