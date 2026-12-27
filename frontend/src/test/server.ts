import { http, HttpResponse, type JsonBodyType } from "msw";
import { setupServer } from "msw/node";

import type { Units } from "../api/types";
import { currentWeather, DUBLIN, DUBLIN_OHIO, forecast, problem, USER, weatherMeta } from "./data";

const url = (path: string) => `${window.location.origin}/api/v1${path}`;

export function reply(data: JsonBodyType, meta: object = { request_id: "test" }) {
  return HttpResponse.json({ data, meta });
}

export function fail(
  status: number,
  code: string,
  { headers, ...changes }: Parameters<typeof problem>[2] & { headers?: HeadersInit } = {},
) {
  return HttpResponse.json(problem(status, code, changes), {
    status,
    headers: {
      ...Object.fromEntries(new Headers(headers)),
      "Content-Type": "application/problem+json",
    },
  });
}

type Method = "get" | "post" | "delete";

/** Replace one answer of the backend in one test. */
export function answer(
  method: Method,
  path: string,
  resolver: Parameters<(typeof http)["get"]>[1],
): void {
  server.use(http[method](url(path), resolver));
}

export const tokens = (accessToken: string) =>
  reply({ access_token: accessToken, token_type: "Bearer", expires_in: 900, refresh_token: null });

const unitsOf = (request: Request) =>
  (new URL(request.url).searchParams.get("units") ?? "metric") as Units;

/** A backend where everything works, for someone who has an account but no data yet. */
export const server = setupServer(
  http.get(url("/weather/search"), () => reply([DUBLIN, DUBLIN_OHIO])),
  http.get(url("/weather/current"), ({ request }) => {
    const units = unitsOf(request);
    const weather = currentWeather(units === "imperial" ? { temperature: 47.1 } : {});
    return reply(weather, weatherMeta(units));
  }),
  http.get(url("/weather/forecast"), ({ request }) =>
    reply(forecast(), weatherMeta(unitsOf(request))),
  ),
  http.post(url("/auth/register"), () => reply(USER)),
  http.post(url("/auth/login"), () => tokens("first-token")),
  http.post(url("/auth/refresh"), () => fail(401, "invalid_refresh_token")),
  http.post(url("/auth/logout"), () => new HttpResponse(null, { status: 204 })),
  http.get(url("/users/me"), () => reply(USER)),
  http.get(url("/weather/favourites"), () => reply([])),
  http.get(url("/weather/history"), () => reply([], { request_id: "test", next_cursor: null })),
  http.post(url("/weather/history"), () => reply(null)),
);
