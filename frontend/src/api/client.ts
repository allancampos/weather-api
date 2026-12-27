import { createApiClient, unwrap } from "./request";
import { fetchWithSession } from "./session";
import type { Coordinates, Credentials, Place, Units } from "./types";

const open = createApiClient();
const protectedApi = createApiClient(fetchWithSession);

/**
 * No signal to cancel these: the request has already counted towards the limit, and a late answer is
 * still worth keeping for the next time someone opens this place.
 */
export type WeatherRequest = { where: Coordinates; units: Units };

function toQuery({ where, units }: WeatherRequest) {
  return { lat: where.latitude, lon: where.longitude, units };
}

export const api = {
  searchPlaces: (city: string, signal: AbortSignal) =>
    unwrap(open.GET("/api/v1/weather/search", { params: { query: { city } }, signal })),

  getCurrent: (request: WeatherRequest) =>
    unwrap(open.GET("/api/v1/weather/current", { params: { query: toQuery(request) } })),

  getForecast: (request: WeatherRequest) =>
    unwrap(open.GET("/api/v1/weather/forecast", { params: { query: toQuery(request) } })),

  register: (credentials: Credentials) =>
    unwrap(open.POST("/api/v1/auth/register", { body: credentials })),

  getProfile: (signal: AbortSignal) => unwrap(protectedApi.GET("/api/v1/users/me", { signal })),

  listFavourites: (signal: AbortSignal) =>
    unwrap(protectedApi.GET("/api/v1/weather/favourites", { signal })),

  addFavourite: (place: Place) =>
    unwrap(protectedApi.POST("/api/v1/weather/favourites", { body: place })),

  removeFavourite: (cityId: string) =>
    unwrap(
      protectedApi.DELETE("/api/v1/weather/favourites/{city_id}", {
        params: { path: { city_id: cityId } },
      }),
    ),

  readHistory: (cursor: string | null, signal: AbortSignal) =>
    unwrap(protectedApi.GET("/api/v1/weather/history", { params: { query: { cursor } }, signal })),

  recordSearch: (query: string, place: Place) =>
    unwrap(protectedApi.POST("/api/v1/weather/history", { body: { query, place } })),
};
