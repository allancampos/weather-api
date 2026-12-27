import type { ForecastDay, Units } from "../api/types";
import { toCelsius } from "./units";

const COLD = [46, 109, 180] as const;
const MILD = [150, 163, 174] as const;
const HOT = [205, 84, 46] as const;
const COLD_AT = 0;
const MILD_AT = 14;
const HOT_AT = 28;

/** Blue is cold and red is hot. Fixed temperatures, so a colour means the same in every city. */
export function temperatureColour(value: number, units: Units): string {
  const celsius = toCelsius(value, units);
  const isWarm = celsius > MILD_AT;
  const distance = isWarm
    ? (celsius - MILD_AT) / (HOT_AT - MILD_AT)
    : (MILD_AT - celsius) / (MILD_AT - COLD_AT);
  const share = Math.min(1, distance);
  const end = isWarm ? HOT : COLD;
  const channels = MILD.map((from, index) =>
    Math.round(from + ((end[index] ?? from) - from) * share),
  );
  return `rgb(${channels.join(" ")})`;
}

export type Range = { min: number; max: number };

/** One scale for all five days, so their bars can be compared. */
export function weekRange(days: ForecastDay[]): Range {
  return {
    min: Math.min(...days.map((day) => day.temperature_min)),
    max: Math.max(...days.map((day) => day.temperature_max)),
  };
}

/** Where a value lies in a range, from 0 to 1. The middle, when the range has no width. */
export function positionIn({ min, max }: Range, value: number): number {
  return max === min ? 0.5 : (value - min) / (max - min);
}
