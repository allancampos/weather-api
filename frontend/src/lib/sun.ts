import { cityHour } from "./time";

/** The sun's path over one day on the city's clock, simplified to a wave. */
export type SunCourse = { noon: number; dayLength: number; sunrise: number; sunset: number };

/** Null near the poles, on days when the sun does not rise or does not set. */
export function sunCourse(
  sunrise: string | null,
  sunset: string | null,
  offsetSeconds: number,
): SunCourse | null {
  if (sunrise === null || sunset === null) return null;
  const dayLength = (Date.parse(sunset) - Date.parse(sunrise)) / 3_600_000;
  if (dayLength <= 0 || dayLength >= 24) return null;
  const riseHour = cityHour(sunrise, offsetSeconds);
  return {
    noon: riseHour + dayLength / 2,
    dayLength,
    sunrise: riseHour,
    sunset: (riseHour + dayLength) % 24,
  };
}

/** From -1 at the lowest point of the night to 1 at noon. */
export function sunHeight(course: SunCourse, hour: number): number {
  return Math.cos(((hour - course.noon) / 24) * 2 * Math.PI);
}

/** Where the sun crosses the horizon. Long summer days have a low one, winter days a high one. */
export function horizonHeight(course: SunCourse): number {
  return Math.cos((course.dayLength / 24) * Math.PI);
}

/** Hours to the nearest sunrise or sunset. */
export function hoursFromHorizon(course: SunCourse, hour: number): number {
  const distance = (a: number, b: number) => {
    const difference = Math.abs(a - b) % 24;
    return Math.min(difference, 24 - difference);
  };
  return Math.min(distance(hour, course.sunrise), distance(hour, course.sunset));
}
