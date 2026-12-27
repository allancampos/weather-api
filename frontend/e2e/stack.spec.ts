/** What only the real containers can show: Nginx, the migrations and the network between them. */
import { spawnSync } from "node:child_process";

import { expect, newEmail, PASSWORD, register, test } from "./app";

test("an account survives a reload", async ({ page }) => {
  const email = await register(page);
  await page.goto("/profile");
  await expect(page.getByText(email)).toBeVisible();
});

test("every address of the web app works, and a missing file is an error", async ({ request }) => {
  const page = await request.get("/weather/53.3498/-6.2603");
  expect(page.status()).toBe(200);
  expect(page.headers()).toMatchObject({
    "cache-control": "no-cache",
    "content-security-policy": expect.stringContaining("script-src 'self'"),
    "x-content-type-options": "nosniff",
  });

  const script = /\/assets\/index-[^"]+\.js/.exec(await page.text())?.[0] ?? "not found";
  const asset = await request.get(script);
  expect(asset.status()).toBe(200);
  expect(asset.headers()["cache-control"]).toContain("immutable");
  // An old page asks for files of an old version. Answering with index.html would be confusing.
  expect((await request.get("/assets/old.js")).status()).toBe(404);
});

test("the API answers through Nginx", async ({ request }) => {
  const health = await request.get("/api/v1/health");
  expect(await health.json()).toMatchObject({
    data: { status: "ok", database: "ok", redis: "ok" },
  });
  expect((await request.get("/api/v1/docs")).headers()).not.toHaveProperty(
    "content-security-policy",
  );
});

// Last, because it uses up the logins of this minute.
test("a visitor cannot escape the limits, and does not use up those of others", async ({
  request,
}) => {
  const statuses: number[] = [];
  for (let attempt = 1; attempt <= 21; attempt += 1) {
    const reply = await request.post("/api/v1/auth/login", {
      headers: { "X-Forwarded-For": `198.51.100.${attempt}` },
      data: { email: newEmail(), password: PASSWORD },
    });
    statuses.push(reply.status());
  }
  expect(statuses.at(-1)).toBe(429);

  // Someone else: the web container itself, which has an address of its own.
  const other = spawnSync(
    "docker",
    [
      ...["compose", "exec", "-T", "web", "wget", "-S", "-O", "-"],
      ...["--header", "Content-Type: application/json"],
      ...["--post-data", JSON.stringify({ email: newEmail(), password: PASSWORD })],
      "http://127.0.0.1:8080/api/v1/auth/login",
    ],
    { cwd: "..", encoding: "utf8" },
  );
  expect(other.stderr).toContain("401 Unauthorized");
});
