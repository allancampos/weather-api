import { randomInt } from "node:crypto";

import { DUBLIN_PATH, expect, OHIO_PATH, search, setOutage, test, weatherNow } from "./app";

test("a visitor finds the right one of two cities and reads its weather", async ({ page }) => {
  await page.goto("/");
  await search(page, "dublin");
  await page.getByRole("link", { name: "Dublin Ohio, United States" }).click();

  await expect(page).toHaveURL(OHIO_PATH);
  await expect(page).toHaveTitle("Weather in Dublin | Atmos");
  const now = weatherNow(page, "Dublin");
  await expect(now).toContainText("Ohio, United States");
  await expect(now).toContainText("10°Celsius");
  await expect(now).toContainText("Feels like 8°");
  await expect(page.getByText("1009 hPa")).toBeVisible();

  // Five days, and the steps of the day that is chosen.
  const days = page.getByRole("button", { name: /High/ });
  await expect(days).toHaveCount(5);
  await days.nth(1).click();
  await expect(days.nth(1)).toHaveAttribute("aria-pressed", "true");
  const steps = page.getByRole("region", { name: "Forecast in steps of three hours" });
  await expect(steps.getByRole("listitem")).toHaveCount(8);
});

test("the landing page shows live weather for its five cities", async ({ page }) => {
  await page.goto("/");
  const cities = page.getByRole("region", { name: "Five cities at this moment" });
  await expect(cities.getByRole("link")).toHaveCount(5);
  await expect(cities.getByText("light rain")).toHaveCount(5);
});

test("units come from the backend and survive a reload", async ({ page }) => {
  await page.goto(DUBLIN_PATH);
  await expect(weatherNow(page, "Dublin")).toContainText("3°Celsius");

  await page.getByText("°F").click();
  await expect(weatherNow(page, "Dublin")).toContainText("38°Fahrenheit");
  await expect(page.getByText("5 mph from SW")).toBeVisible();

  await page.reload();
  await expect(weatherNow(page, "Dublin")).toContainText("38°Fahrenheit");
});

test("an unknown city gives advice, not an error", async ({ page }) => {
  await page.goto("/");
  await search(page, "Qwertyville");
  await expect(page.getByText("No city called “Qwertyville”")).toBeVisible();
});

test("a place OpenWeather fails for can be tried again", async ({ page, request }) => {
  const latitude = randomInt(100_000, 200_000) / 10_000; // Every browser needs its own.
  await setOutage(request, latitude, true);
  await page.goto(`/weather/${latitude}/40`);
  const alerts = page.getByRole("alert");
  await expect(alerts).toHaveCount(2); // The weather now and the forecast fail separately.
  await expect(alerts.first()).toContainText("The weather service can’t be reached.");

  await setOutage(request, latitude, false);
  await alerts.first().getByRole("button", { name: "Try again" }).click();
  await expect(weatherNow(page, `Town ${latitude}`)).toBeVisible();
  await expect(alerts).toHaveCount(1);
});

test("someone who asks too often is told how long to wait", async ({ page, request }) => {
  // The page and this loop share one address, and so one limit.
  for (let sent = 0; sent < 60; sent += 1) {
    await request.get("/api/v1/weather/search?city=oslo");
  }
  await page.goto("/");
  await search(page, "Lima");
  await expect(page.getByRole("search").getByRole("alert")).toHaveText(
    /Too many requests\. Try again in \d+ seconds?\./,
  );
});

test("the browser talks to our own server only, and never sees the API key", async ({
  page,
  baseURL,
}) => {
  const origins = new Set<string>();
  const replies: Promise<string>[] = [];
  page.on("request", (request) => origins.add(new URL(request.url()).origin));
  page.on("response", (response) => {
    if (response.request().resourceType() !== "font") replies.push(response.text());
  });
  await page.goto(DUBLIN_PATH);
  await expect(weatherNow(page, "Dublin")).toBeVisible();
  await page.waitForLoadState("networkidle");

  expect([...origins]).toEqual([baseURL]);
  expect((await Promise.all(replies)).join("\n")).not.toContain("test-openweather-key");
});
