import type { Units } from "../api/types";

const POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"] as const;
const METRES_PER_MILE = 1609.344;
// OpenWeather never reports more than this, so it means "at least".
const MAX_VISIBILITY_M = 10_000;

export function formatTemperature(value: number): string {
  const degrees = Math.round(value);
  // A real minus sign, which is as wide as a digit. -0.4 rounds to -0 and must not get one.
  return `${degrees < 0 ? "−" : ""}${Math.abs(degrees)}°`;
}

export function fromCelsius(celsius: number, units: Units): number {
  return units === "imperial" ? (celsius * 9) / 5 + 32 : celsius;
}

export function toCelsius(value: number, units: Units): number {
  return units === "imperial" ? ((value - 32) * 5) / 9 : value;
}

export function formatWindSpeed(speed: number, units: Units): string {
  return units === "imperial" ? `${Math.round(speed)} mph` : `${Math.round(speed)} m/s`;
}

export function compassPoint(degrees: number): string {
  return POINTS[Math.round(degrees / 45) % POINTS.length] ?? "N";
}

export function formatVisibility(metres: number, units: Units): string {
  const distance = units === "imperial" ? metres / METRES_PER_MILE : metres / 1000;
  const text = `${Number(distance.toFixed(1))} ${units === "imperial" ? "mi" : "km"}`;
  return metres >= MAX_VISIBILITY_M ? `${text} or more` : text;
}
