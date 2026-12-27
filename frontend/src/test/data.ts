/** Made-up replies, for tests only. The types come from the backend, so they cannot drift apart. */
import type {
  Condition,
  CurrentWeather,
  Favourite,
  Forecast,
  HistoryEntry,
  Place,
  Problem,
  Units,
  User,
  WeatherMeta,
} from "../api/types";

export const DUBLIN: Place = {
  name: "Dublin",
  state: "Leinster",
  country_code: "IE",
  latitude: 53.3498,
  longitude: -6.2603,
};
export const DUBLIN_OHIO: Place = {
  name: "Dublin",
  state: "Ohio",
  country_code: "US",
  latitude: 40.0992,
  longitude: -83.1141,
};

export const CREDENTIALS = { email: "ada@example.com", password: "correct horse battery" };

const RAIN: Condition = { code: "rain", description: "light rain", icon: "rain-day" };

export function currentWeather(changes: Partial<CurrentWeather> = {}): CurrentWeather {
  return {
    location: { ...DUBLIN, utc_offset_seconds: 0 },
    observed_at: "2026-12-26T12:50:00Z",
    condition: RAIN,
    temperature: 8.4,
    feels_like: 5.9,
    humidity_percent: 87,
    pressure_hpa: 1009,
    visibility_m: 10_000,
    wind: { speed: 5.1, gust: 9.3, direction_degrees: 230 },
    sunrise: "2026-12-26T08:39:00Z",
    sunset: "2026-12-26T16:11:00Z",
    ...changes,
  };
}

export function forecast(): Forecast {
  return {
    location: { ...DUBLIN, utc_offset_seconds: 0 },
    days: ["2026-12-26", "2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30"].map(
      (date, index) => ({
        date,
        is_partial: index === 0,
        condition: RAIN,
        temperature_min: index,
        temperature_max: index + 6,
        precipitation_chance_percent: index * 10,
        steps: ["12", "15", "18"].map((hour, step) => ({
          at: `${date}T${hour}:00:00Z`,
          condition: RAIN,
          temperature: index + step,
          feels_like: index,
          humidity_percent: 80,
          precipitation_chance_percent: index * 10,
          wind: { speed: 4, gust: null, direction_degrees: 180 },
        })),
      }),
    ),
  };
}

export function weatherMeta(units: Units, changes: Partial<WeatherMeta> = {}): WeatherMeta {
  return {
    request_id: "test",
    units,
    fetched_at: "2026-12-26T12:55:00Z",
    stale: false,
    ...changes,
  };
}

export const USER: User = {
  id: "01a2b000-0000-7000-8000-000000000001",
  email: CREDENTIALS.email,
  created_at: "2026-12-01T10:00:00Z",
};

export function favourite(place: Place, id = "favourite-1"): Favourite {
  return { ...place, id, created_at: "2026-12-20T10:00:00Z" };
}

export function historyEntry(changes: Partial<HistoryEntry> = {}): HistoryEntry {
  return {
    id: "entry-1",
    query: "dublin",
    place: DUBLIN,
    temperature_celsius: 8.4,
    condition_code: "rain",
    searched_at: "2026-12-26T12:00:00Z",
    ...changes,
  };
}

export function problem(status: number, code: string, changes: Partial<Problem> = {}): Problem {
  return {
    type: "about:blank",
    title: code,
    status,
    detail: `Developer text for ${code}`,
    code,
    request_id: "test",
    ...changes,
  };
}
