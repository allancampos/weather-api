/**
 * Times in a city are shown on that city's own clock. We shift the moment by the city's offset and
 * then format it as if it were UTC, so the visitor's own time zone never plays a part.
 */
const DAY_MS = 86_400_000;

function onCityClock(moment: Date | string, offsetSeconds: number): Date {
  return new Date(new Date(moment).getTime() + offsetSeconds * 1000);
}

function formatter(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  return new Intl.DateTimeFormat("en-GB", { ...options, timeZone: "UTC" });
}

const clock = formatter({ hour: "2-digit", minute: "2-digit" });
const weekday = formatter({ weekday: "long" });
const dayAndMonth = formatter({ day: "numeric", month: "long" });

export function cityTime(moment: Date | string, offsetSeconds: number): string {
  return clock.format(onCityClock(moment, offsetSeconds));
}

export function cityWeekday(moment: Date | string, offsetSeconds: number): string {
  return weekday.format(onCityClock(moment, offsetSeconds));
}

/** Hours since midnight on the city's clock, for example 14.5 for half past two. */
export function cityHour(moment: Date | string, offsetSeconds: number): number {
  const shifted = onCityClock(moment, offsetSeconds).getTime();
  return (((shifted % DAY_MS) + DAY_MS) % DAY_MS) / 3_600_000;
}

/** `date` is a plain date such as 2026-12-27, already in the city's calendar. */
export function dayName(date: string, now: Date, offsetSeconds: number): string {
  const today = onCityClock(now, offsetSeconds).toISOString().slice(0, 10);
  return date === today ? "Today" : weekday.format(new Date(date));
}

export function shortDate(date: string): string {
  return dayAndMonth.format(new Date(date));
}

/** For things the visitor did, such as a search. These use the visitor's own clock. */
export function visitorDateTime(moment: string): string {
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(moment),
  );
}

export function visitorDate(moment: string): string {
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "long" }).format(new Date(moment));
}
