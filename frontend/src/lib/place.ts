import type { Coordinates, Place } from "../api/types";

const countries = new Intl.DisplayNames("en", { type: "region" });

export function countryName(code: string): string {
  try {
    return countries.of(code) ?? code;
  } catch {
    return code;
  }
}

/** "Leinster, Ireland". Leaves out a state that only repeats the city. */
export function regionOf({ name, state, country_code }: Place): string {
  const country = countryName(country_code);
  return state !== null && state !== name ? `${state}, ${country}` : country;
}

export function weatherPath({ latitude, longitude }: Coordinates): string {
  return `/weather/${latitude}/${longitude}`;
}

export function isSamePlace(a: Coordinates, b: Coordinates): boolean {
  return a.latitude === b.latitude && a.longitude === b.longitude;
}

/** Null when the address was typed by hand and is not a place on Earth. */
export function readCoordinates(lat?: string, lon?: string): Coordinates | null {
  const latitude = readNumber(lat, 90);
  const longitude = readNumber(lon, 180);
  return latitude === null || longitude === null ? null : { latitude, longitude };
}

function readNumber(text: string | undefined, limit: number): number | null {
  if (text === undefined || !/^-?\d+(\.\d+)?$/.test(text)) return null;
  // The backend keeps four decimals. Doing the same here lets a place match a saved favourite.
  const value = Math.round(Number(text) * 10_000) / 10_000 + 0;
  return Math.abs(value) <= limit ? value : null;
}

/** Only the five fields that the backend accepts. A favourite, for example, has more. */
export function toPlace({ name, state, country_code, latitude, longitude }: Place): Place {
  return { name, state, country_code, latitude, longitude };
}

/**
 * The place someone picked travels with the link, because coordinates alone can come back with
 * another name: the middle of London is "City of Westminster".
 */
export function readPlaceState(state: unknown): Place | null {
  if (typeof state !== "object" || state === null || !("place" in state)) return null;
  return state.place as Place;
}
