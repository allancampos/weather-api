import { HttpResponse } from "msw";
import { beforeEach, describe, expect, it } from "vitest";

import { CREDENTIALS, USER } from "../test/data";
import { answer, fail, reply, tokens } from "../test/server";
import { api } from "./client";
import { session } from "./session";

const signal = new AbortController().signal;

/** Accepts only one access token, like a backend where all earlier ones have expired. */
function acceptOnly(token: string): void {
  answer("get", "/users/me", ({ request }) =>
    request.headers.get("Authorization") === `Bearer ${token}`
      ? reply(USER)
      : fail(401, "not_authenticated"),
  );
  answer("get", "/weather/favourites", ({ request }) =>
    request.headers.get("Authorization") === `Bearer ${token}`
      ? reply([])
      : fail(401, "not_authenticated"),
  );
}

describe("an expired access token", () => {
  beforeEach(() => session.logIn(CREDENTIALS));

  it("is renewed once for all requests that fail together", async () => {
    let refreshes = 0;
    acceptOnly("second-token");
    answer("post", "/auth/refresh", () => {
      refreshes += 1;
      return tokens("second-token");
    });

    const [profile] = await Promise.all([api.getProfile(signal), api.listFavourites(signal)]);

    expect(profile.data).toEqual(USER);
    expect(refreshes).toBe(1);
  });

  it("sends the body again on the second attempt", async () => {
    const bodies: unknown[] = [];
    answer("post", "/weather/history", async ({ request }) => {
      bodies.push(await request.json());
      return bodies.length === 1 ? fail(401, "not_authenticated") : reply(null);
    });
    answer("post", "/auth/refresh", () => tokens("second-token"));

    const place = { name: "Dublin", state: null, country_code: "IE", latitude: 53, longitude: -6 };
    await api.recordSearch("dublin", place);

    expect(bodies).toEqual([
      { query: "dublin", place },
      { query: "dublin", place },
    ]);
  });

  it("ends the session when it cannot be renewed", async () => {
    acceptOnly("another-token");
    await expect(api.getProfile(signal)).rejects.toMatchObject({ code: "not_authenticated" });
    expect(session.getStatus()).toBe("anonymous");
  });

  it("keeps the session when the server is down for a moment", async () => {
    acceptOnly("another-token");
    answer("post", "/auth/refresh", () => HttpResponse.error());
    await expect(api.getProfile(signal)).rejects.toMatchObject({ code: "network_error" });
    expect(session.getStatus()).toBe("authenticated");
  });
});

describe("the session", () => {
  it("never puts a token in storage", async () => {
    await session.logIn(CREDENTIALS);
    expect(JSON.stringify(localStorage)).not.toContain("first-token");
  });

  it("does not let a late refresh undo a logout", async () => {
    await session.logIn(CREDENTIALS);
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => (release = resolve));
    answer("post", "/auth/refresh", async () => {
      await held;
      return tokens("late-token");
    });

    const refreshing = session.refresh();
    await session.logOut();
    release();
    await refreshing;

    expect(session.getStatus()).toBe("anonymous");
    expect(session.accessToken).toBeNull();
  });

  it("stays when logging out did not reach the server", async () => {
    await session.logIn(CREDENTIALS);
    answer("post", "/auth/logout", () => HttpResponse.error());
    await expect(session.logOut()).rejects.toMatchObject({ code: "network_error" });
    expect(session.getStatus()).toBe("authenticated");
  });

  it("follows a logout in another tab", async () => {
    await session.logIn(CREDENTIALS);
    localStorage.clear(); // Tabs share storage, so this is what the other tab leaves behind.
    session.followOtherTabs(new StorageEvent("storage", { key: "atmos.session" }));
    expect(session.getStatus()).toBe("anonymous");
  });
});

describe("failed requests", () => {
  it("carry the code and the waiting time", async () => {
    answer("get", "/weather/search", () =>
      fail(429, "rate_limited", { headers: { "Retry-After": "12" } }),
    );
    await expect(api.searchPlaces("dublin", signal)).rejects.toMatchObject({
      code: "rate_limited",
      status: 429,
      retryAfterSeconds: 12,
    });
  });

  it("are recognised when a proxy answers instead of the backend", async () => {
    answer("get", "/weather/search", () =>
      HttpResponse.html("<h1>Bad gateway</h1>", { status: 502 }),
    );
    await expect(api.searchPlaces("dublin", signal)).rejects.toMatchObject({
      code: "unexpected_response",
    });
  });
});
