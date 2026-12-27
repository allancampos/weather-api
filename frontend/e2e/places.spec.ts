import {
  DUBLIN_PATH,
  expect,
  submitAccount,
  PASSWORD,
  register,
  search,
  test,
  weatherNow,
} from "./app";

test("a favourite is saved, shown and removed", async ({ page }) => {
  await register(page);
  await expect(page.getByText("No favourites yet")).toBeVisible();

  await search(page, "Dublin");
  await page.getByRole("link", { name: "Dublin Leinster, Ireland" }).click();
  await page.getByRole("button", { name: "Save favourite" }).click();
  await expect(page.getByRole("button", { name: "Remove favourite" })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("button", { name: "Remove favourite" })).toBeVisible();

  await page.getByRole("link", { name: "Favourites" }).click();
  await expect(
    page.getByRole("main").getByRole("link", { name: /Dublin.*light rain/ }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Remove Dublin, Leinster, Ireland" }).click();
  await expect(page.getByText("No favourites yet")).toBeVisible();
});

test("a picked city is recorded once and opens the dashboard next time", async ({ page }) => {
  await register(page);
  await search(page, "oslo");
  await page.getByRole("link", { name: "Oslo Norway" }).click();
  await expect(weatherNow(page, "Oslo")).toBeVisible();
  await page.reload(); // Looking again is not another search.
  await expect(weatherNow(page, "Oslo")).toBeVisible();
  await search(page, "lima");
  await page.getByRole("link", { name: "Lima Peru" }).click();
  await expect(weatherNow(page, "Lima")).toBeVisible();

  await page.getByRole("link", { name: "History" }).click();
  const entries = page.getByRole("main").getByRole("listitem");
  await expect(entries).toHaveText([/^Lima, Peru.*“lima”.*24°$/, /^Oslo, Norway.*“oslo”.*0°$/]);

  await page.goto("/dashboard");
  await expect(weatherNow(page, "Lima")).toBeVisible();
});

test("a long history loads one page at a time", async ({ page, request }) => {
  const email = await register(page);
  const login = await request.post("/api/v1/auth/login", {
    data: { email, password: PASSWORD },
    headers: { "X-Client-Type": "native" },
  });
  const { data } = (await login.json()) as { data: { access_token: string } };
  for (let number = 1; number <= 25; number += 1) {
    const reply = await request.post("/api/v1/weather/history", {
      headers: { Authorization: `Bearer ${data.access_token}` },
      data: {
        query: `town ${number}`,
        place: {
          name: `Town ${number}`,
          state: null,
          country_code: "IE",
          latitude: number,
          longitude: 5,
        },
      },
    });
    expect(reply.status()).toBe(201);
  }

  await page.goto("/history");
  const entries = page.getByRole("main").getByRole("listitem");
  await expect(entries).toHaveCount(20);
  await expect(entries.first()).toContainText("Town 25");
  await page.getByRole("button", { name: "Show older searches" }).click();
  await expect(entries).toHaveCount(25);
  await expect(entries.last()).toContainText("Town 1,");
  await expect(page.getByRole("button", { name: "Show older searches" })).toBeHidden();
});

test("a search without a connection fails at once, and repeats itself afterwards", async ({
  page,
  context,
}) => {
  await register(page);
  await context.setOffline(true);
  await search(page, "Dublin");
  const alert = page.getByRole("search").getByRole("alert");
  await expect(alert).toContainText("Atmos can’t be reached. Check your connection");

  await context.setOffline(false);
  // Nobody has to press "Try again".
  await expect(page.getByRole("link", { name: "Dublin Ohio, United States" })).toBeVisible();
});

test("a page that was never opened says why it cannot load offline", async ({ page, context }) => {
  await register(page);
  await context.setOffline(true);
  await page.getByRole("link", { name: "Profile" }).click();
  await expect(page.getByRole("heading", { name: "You’re offline" })).toBeVisible();

  await context.setOffline(false);
  await page.getByRole("link", { name: "Reload" }).click();
  await expect(page.getByText("Member since")).toBeVisible(); // Still logged in.
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("every page fits and the tab bar leads everywhere", async ({ page }) => {
    const email = await register(page);
    await page.goto(DUBLIN_PATH);
    await page.getByRole("button", { name: "Save favourite" }).click();
    await expect(page.getByRole("button", { name: "Remove favourite" })).toBeVisible();
    const fits = () =>
      page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
    expect(await fits()).toBe(true);

    const tabs = page.getByRole("navigation", { name: "Main" });
    for (const [tab, path] of [
      ["Favourites", "/favourites"],
      ["History", "/history"],
      ["Profile", "/profile"],
      ["Dashboard", "/dashboard"],
    ] as const) {
      await tabs.getByRole("link", { name: tab }).click();
      await expect(page).toHaveURL(path);
      await page.waitForLoadState("networkidle");
      expect(await fits(), `${path} is wider than the screen`).toBe(true);
    }

    await tabs.getByRole("link", { name: "Profile" }).click();
    await page.getByRole("button", { name: "Log out" }).click();
    for (const path of ["/", "/login"]) {
      await page.goto(path);
      expect(await fits(), `${path} is wider than the screen`).toBe(true);
    }
    await submitAccount(page, "Log in", email);
    await expect(page).toHaveURL("/dashboard");
  });
});
