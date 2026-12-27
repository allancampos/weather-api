import { DUBLIN_PATH, expect, submitAccount, newEmail, register, test, weatherNow } from "./app";

test("signing up from a city returns there, ready to save it", async ({ page }) => {
  await page.goto(DUBLIN_PATH);
  await page.getByRole("link", { name: "Log in to save" }).click();
  await page.getByRole("link", { name: "Create an account" }).click();
  await submitAccount(page, "Create account", newEmail());

  await expect(page).toHaveURL(DUBLIN_PATH);
  await expect(page.getByRole("button", { name: "Save favourite" })).toBeVisible();
});

test("a session survives a reload, and scripts cannot reach its tokens", async ({
  page,
  context,
}) => {
  const email = await register(page);
  await page.goto("/profile");
  await expect(page.getByText(email)).toBeVisible();

  const cookies = await context.cookies(new URL("/api/v1/auth", page.url()).href);
  expect(cookies).toEqual([
    expect.objectContaining({
      name: "atmos_refresh",
      httpOnly: true,
      secure: true,
      sameSite: "Strict",
      path: "/api/v1/auth",
    }),
  ]);
  const visible = await page.evaluate(
    () => JSON.stringify(Object.entries(localStorage)) + document.cookie,
  );
  expect(visible).not.toContain(cookies[0]?.value);
  expect(visible).not.toContain("eyJ"); // How every JWT begins.
});

test("an access token that stops working is renewed without anyone noticing", async ({ page }) => {
  await register(page);
  let refused = 0;
  // Damage the first request only. The backend itself then answers 401.
  await page.route(
    "**/api/v1/users/me",
    (route) =>
      route.continue({ headers: { ...route.request().headers(), authorization: "Bearer old" } }),
    { times: 1 },
  );
  page.on("response", (reply) => {
    if (reply.url().endsWith("/users/me") && reply.status() === 401) refused += 1;
  });
  await page.getByRole("link", { name: "Profile" }).click();

  await expect(page.getByText("Member since")).toBeVisible();
  expect(refused).toBe(1);
});

test("a session that ended elsewhere leads to the login page and back", async ({
  page,
  context,
}) => {
  const email = await register(page);
  await context.clearCookies();
  await page.goto("/history");
  await expect(page).toHaveURL("/login");

  await submitAccount(page, "Log in", email);
  await expect(page).toHaveURL("/history");
});

test("logging out ends the session in every tab", async ({ page, context }) => {
  await register(page);
  const other = await context.newPage();
  await other.goto("/favourites");
  await expect(other.getByRole("heading", { name: "Favourite cities" })).toBeVisible();

  await page.goto("/profile");
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL("/");
  await expect(other).toHaveURL("/login");
  expect(await context.cookies()).toEqual([]);

  await page.goto("/dashboard");
  await expect(page).toHaveURL("/login");
});

test("two tabs that open at the same moment both keep the session", async ({ page, context }) => {
  await register(page);
  const tabs = await Promise.all([context.newPage(), context.newPage(), context.newPage()]);
  await Promise.all(tabs.map((tab) => tab.goto("/profile")));
  for (const tab of tabs) await expect(tab.getByText("Member since")).toBeVisible();
});

test("the backend's answers reach the right field", async ({ page, context }) => {
  const email = await register(page);
  await context.clearCookies();

  await page.goto("/login");
  await page.evaluate(() => localStorage.clear());
  await page.goto("/login");
  await submitAccount(page, "Log in", email, "not the password");
  await expect(page.getByRole("alert")).toHaveText("The email address or password is wrong.");

  await page.getByRole("link", { name: "Create an account" }).click();
  await submitAccount(page, "Create account", email);
  await expect(page.getByLabel("Email address")).toHaveAccessibleDescription(
    /already an account with this email address/,
  );
});

test("the next person on this computer sees nothing of the last one", async ({ page }) => {
  await register(page);
  await page.goto(DUBLIN_PATH);
  await page.getByRole("button", { name: "Save favourite" }).click();
  await expect(page.getByRole("button", { name: "Remove favourite" })).toBeVisible();
  await page.getByRole("link", { name: "Profile" }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL("/");

  // Without a reload, so anything left in memory would show.
  await page.getByRole("link", { name: "Log in" }).click();
  await page.getByRole("link", { name: "Create an account" }).click();
  await submitAccount(page, "Create account", newEmail());
  await expect(page.getByText("No favourites yet")).toBeVisible();
  await expect(weatherNow(page, "Dublin")).toBeHidden();
});
