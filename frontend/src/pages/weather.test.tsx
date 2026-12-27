import { screen, waitFor, within } from "@testing-library/react";
import { HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  currentWeather,
  DUBLIN,
  DUBLIN_OHIO,
  favourite,
  historyEntry,
  weatherMeta,
} from "../test/data";
import { openApp, openAppLoggedIn } from "../test/render";
import { answer, fail, reply } from "../test/server";

const DUBLIN_PATH = "/weather/53.3498/-6.2603";

beforeEach(() => {
  // Only the date is fixed. Timers keep running, because the tests wait for real promises.
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-12-26T13:00:00Z") });
  return () => vi.useRealTimers();
});

describe("searching", () => {
  async function searchFor(text: string, user: ReturnType<typeof openApp>["user"]) {
    await user.type(
      await screen.findByRole("searchbox", { name: "Search for a city" }),
      `${text}{Enter}`,
    );
    return within(screen.getByRole("search"));
  }

  it("lets the visitor choose between cities with the same name", async () => {
    const { user, router } = openApp("/");
    const results = await searchFor("dublin", user);
    await user.click(await results.findByRole("link", { name: /Ohio, United States/ }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/weather/40.0992/-83.1141"));
    // The picked name wins over the one that belongs to the coordinates.
    expect(await screen.findByText("Ohio, United States")).toBeVisible();
    expect(await screen.findByRole("heading", { name: "Dublin", level: 1 })).toBeVisible();
  });

  it("records the choice once for someone who is logged in", async () => {
    const recorded: unknown[] = [];
    answer("post", "/weather/history", async ({ request }) => {
      recorded.push(await request.json());
      return reply(null);
    });
    const { user } = await openAppLoggedIn("/profile");
    const results = await searchFor("dublin", user);
    await user.click(await results.findByRole("link", { name: /Ohio/ }));
    await screen.findByRole("heading", { name: "Dublin" });
    await waitFor(() => expect(recorded).toEqual([{ query: "dublin", place: DUBLIN_OHIO }]));
  });

  it("records nothing for a visitor", async () => {
    let requests = 0;
    answer("post", "/weather/history", () => {
      requests += 1;
      return reply(null);
    });
    const { user } = openApp("/");
    const results = await searchFor("dublin", user);
    await user.click(await results.findByRole("link", { name: /Ohio/ }));
    await screen.findByRole("heading", { name: "Next five days" });
    expect(requests).toBe(0);
  });

  it("says when nothing matches, and closes with Escape", async () => {
    answer("get", "/weather/search", () => reply([]));
    const { user } = openApp("/");
    const results = await searchFor("Atlantis", user);
    expect(await results.findByText(/No city called “Atlantis”/)).toBeVisible();
    await user.keyboard("{Escape}");
    expect(results.queryByText(/No city called/)).not.toBeInTheDocument();
  });

  it("says how long to wait after too many requests", async () => {
    answer("get", "/weather/search", () =>
      fail(429, "rate_limited", { headers: { "Retry-After": "12" } }),
    );
    const { user } = openApp("/");
    const results = await searchFor("dublin", user);
    expect(await results.findByRole("alert")).toHaveTextContent("Try again in 12 seconds");
  });
});

describe("weather page", () => {
  it("shows everything the brief asks for", async () => {
    openApp(DUBLIN_PATH);
    const now = await screen.findByRole("region", { name: "Weather now in Dublin" });
    expect(now).toHaveTextContent("8°");
    expect(now).toHaveTextContent("light rain");
    expect(within(now).getByRole("figure")).toHaveAccessibleName(
      "Sunrise 08:39, sunset 16:11. The sun is up now.",
    );
    for (const [name, value] of [
      ["Wind", "5 m/s from SW"],
      ["Humidity", "87%"],
      ["Pressure", "1009 hPa"],
      ["Visibility", "10 km or more"],
      ["Sunrise", "08:39"],
      ["Sunset", "16:11"],
    ] as const) {
      expect(screen.getByText(name).nextElementSibling).toHaveTextContent(value);
    }
    expect(await screen.findAllByRole("button", { name: /Low.*High/ })).toHaveLength(5);
  });

  it("shows the steps of the day that is picked", async () => {
    const { user } = openApp(DUBLIN_PATH);
    const today = await screen.findByRole("button", { name: /^Today/ });
    expect(today).toHaveAttribute("aria-pressed", "true");

    await user.click(screen.getByRole("button", { name: /^Tuesday/ }));

    expect(today).toHaveAttribute("aria-pressed", "false");
    const steps = screen.getByRole("region", { name: /steps of three hours/ });
    expect(within(steps).getAllByRole("listitem")[0]).toHaveTextContent("12:00light rain3°");
  });

  it("keeps a heading when the weather cannot be shown", async () => {
    answer("get", "/weather/current", () => fail(504, "provider_timeout"));
    openApp(DUBLIN_PATH);
    expect(await screen.findByRole("alert")).toHaveTextContent("took too long");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Weather");
  });

  it("switches units, and never labels old numbers with the new unit", async () => {
    const { user } = openApp(DUBLIN_PATH);
    const now = await screen.findByRole("region", { name: "Weather now in Dublin" });
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => (release = resolve));
    answer("get", "/weather/current", async () => {
      await held;
      return reply(currentWeather({ temperature: 47.1 }), weatherMeta("imperial"));
    });

    await user.click(screen.getByRole("radio", { name: "Fahrenheit" }));
    expect(now).toHaveTextContent("8°Celsius");
    release();
    await waitFor(() => expect(now).toHaveTextContent("47°Fahrenheit"));
    expect(screen.getByText("Wind").nextElementSibling).toHaveTextContent("5 mph from SW");
    expect(localStorage.getItem("atmos.units")).toBe("imperial");
  });

  it("warns that the weather is old", async () => {
    answer("get", "/weather/current", () =>
      reply(currentWeather(), weatherMeta("metric", { stale: true })),
    );
    openApp(DUBLIN_PATH);
    expect(await screen.findByText(/the last weather we have, from 12:55/)).toBeVisible();
  });

  it("keeps the forecast when only the current weather fails, and can try again", async () => {
    answer("get", "/weather/current", () => fail(504, "provider_timeout"));
    const { user } = openApp(DUBLIN_PATH);
    expect(await screen.findByRole("alert")).toHaveTextContent("took too long");
    expect(await screen.findByRole("button", { name: /^Today/ })).toBeVisible();

    answer("get", "/weather/current", () => reply(currentWeather(), weatherMeta("metric")));
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("region", { name: /Weather now/ })).toBeVisible();
  });

  it("explains missing sun times and readings", async () => {
    answer("get", "/weather/current", () =>
      reply(
        currentWeather({
          sunrise: null,
          sunset: null,
          visibility_m: null,
          wind: { speed: 0, gust: null, direction_degrees: null },
        }),
        weatherMeta("metric"),
      ),
    );
    openApp(DUBLIN_PATH);
    expect(await screen.findByText(/sun doesn’t rise or set/)).toBeVisible();
    expect(screen.getByText("Not reported")).toBeVisible();
  });

  it.each(["/weather/95/0", "/weather/here/there", "/nowhere"])(
    "has no page at %s",
    async (path) => {
      openApp(path);
      expect(await screen.findByRole("heading", { name: "There’s no page here" })).toBeVisible();
    },
  );
});

describe("favourites", () => {
  it("can be saved and removed from the weather page", async () => {
    let saved = [] as ReturnType<typeof favourite>[];
    answer("get", "/weather/favourites", () => reply(saved));
    answer("post", "/weather/favourites", async ({ request }) => {
      // Exactly a search result: the time offset that the weather reply adds must be gone.
      expect(await request.json()).toEqual(DUBLIN);
      saved = [favourite(DUBLIN)];
      return reply(favourite(DUBLIN));
    });
    answer("delete", "/weather/favourites/favourite-1", () => {
      saved = [];
      return new HttpResponse(null, { status: 204 });
    });

    const { user } = await openAppLoggedIn(DUBLIN_PATH);
    await user.click(await screen.findByRole("button", { name: "Save favourite" }));
    await user.click(await screen.findByRole("button", { name: "Remove favourite" }));
    expect(await screen.findByRole("button", { name: "Save favourite" })).toBeVisible();
  });

  it("says when there are ten already", async () => {
    answer("post", "/weather/favourites", () => fail(409, "favourite_limit_reached"));
    const { user } = await openAppLoggedIn(DUBLIN_PATH);
    await user.click(await screen.findByRole("button", { name: "Save favourite" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("You have ten favourites");
  });

  it("asks visitors to log in and brings them back", async () => {
    const { user, router } = openApp(DUBLIN_PATH);
    await user.click(await screen.findByRole("link", { name: "Log in to save" }));
    await user.type(await screen.findByLabelText("Email address"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "correct horse battery{Enter}");
    expect(await screen.findByRole("button", { name: "Save favourite" })).toBeVisible();
    expect(router.state.location.pathname).toBe(DUBLIN_PATH);
  });

  it("disappears from the list, also when another tab removed it first", async () => {
    let saved = [favourite(DUBLIN), favourite(DUBLIN_OHIO, "favourite-2")];
    answer("get", "/weather/favourites", () => reply(saved));
    answer("delete", "/weather/favourites/favourite-2", () => {
      saved = [favourite(DUBLIN)];
      return fail(404, "favourite_not_found");
    });
    const { user } = await openAppLoggedIn("/favourites");
    await user.click(
      await screen.findByRole("button", { name: "Remove Dublin, Ohio, United States" }),
    );
    await waitFor(() => expect(screen.getAllByRole("button", { name: /^Remove/ })).toHaveLength(1));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("stay usable while their weather is unavailable", async () => {
    answer("get", "/weather/favourites", () => reply([favourite(DUBLIN)]));
    answer("get", "/weather/current", () => fail(502, "provider_unavailable"));
    await openAppLoggedIn("/favourites");
    const tile = await screen.findByRole("link", { name: /weather service can’t be reached/ });
    expect(tile).toHaveAttribute("href", DUBLIN_PATH);
  });
});

describe("search history", () => {
  it("loads older searches on request, in the chosen unit", async () => {
    localStorage.setItem("atmos.units", "imperial");
    answer("get", "/weather/history", ({ request }) => {
      const isSecondPage = new URL(request.url).searchParams.get("cursor") === "page-2";
      return isSecondPage
        ? reply([historyEntry({ id: "entry-2", query: "old one", temperature_celsius: null })], {
            request_id: "test",
            next_cursor: null,
          })
        : reply([historyEntry({ temperature_celsius: 10 })], {
            request_id: "test",
            next_cursor: "page-2",
          });
    });
    const { user } = await openAppLoggedIn("/history");
    expect(await screen.findByText("50°")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Show older searches" }));
    expect(await screen.findByText(/“old one”/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Show older searches" })).not.toBeInTheDocument();
  });

  it("invites a first search when empty", async () => {
    await openAppLoggedIn("/history");
    expect(await screen.findByText("No searches yet")).toBeVisible();
  });
});

describe("dashboard", () => {
  it("opens with the place looked at last, then favourites and recent searches", async () => {
    answer("get", "/weather/favourites", () => reply([favourite(DUBLIN)]));
    answer("get", "/weather/history", () =>
      reply([historyEntry({ place: DUBLIN_OHIO })], { request_id: "test", next_cursor: null }),
    );
    await openAppLoggedIn("/dashboard");
    expect(await screen.findByText("Ohio, United States")).toBeVisible();
    expect(await screen.findByRole("heading", { name: "Next five days" })).toBeVisible();
    expect(screen.getByRole("link", { name: "See every three hours" })).toHaveAttribute(
      "href",
      "/weather/40.0992/-83.1141",
    );
    expect(screen.getByText(/Searched “dublin”/)).toBeVisible();
  });

  it("uses the first favourite when the history cannot be read", async () => {
    answer("get", "/weather/favourites", () => reply([favourite(DUBLIN)]));
    answer("get", "/weather/history", () => fail(503, "database_unavailable"));
    await openAppLoggedIn("/dashboard");
    expect(await screen.findByRole("region", { name: "Weather now in Dublin" })).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent("Accounts are unavailable");
  });
});

describe("appearance", () => {
  it("switches to dark and remembers it", async () => {
    const { user } = openApp("/");
    await user.click(screen.getByRole("radio", { name: "Dark" }));
    expect(document.documentElement).toHaveClass("dark");
    expect(localStorage.getItem("atmos.theme")).toBe("dark");
    await user.click(screen.getByRole("radio", { name: "Light" }));
    expect(document.documentElement).not.toHaveClass("dark");
  });
});
