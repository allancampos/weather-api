import type { ConditionCode, CurrentWeather } from "../api/types";
import { horizonHeight, hoursFromHorizon, sunCourse, sunHeight } from "./sun";
import { cityHour } from "./time";

/** The colours of a sky from top to bottom, and a text colour that is readable on all of it. */
export type Sky = { top: string; bottom: string; ink: string };

const DARK_INK = "#0d2033";
const LIGHT_INK = "#ffffff";

type Cover = "clear" | "cloud" | "wet" | "storm" | "pale" | "dust";
type Phase = "day" | "night" | "dawn" | "dusk";

const COVER: Record<ConditionCode, Cover> = {
  clear: "clear",
  partly_cloudy: "clear",
  cloudy: "cloud",
  fog: "pale",
  haze: "dust",
  dust: "dust",
  drizzle: "wet",
  rain: "wet",
  sleet: "pale",
  snow: "pale",
  thunderstorm: "storm",
  squall: "storm",
  tornado: "storm",
};

const DAY: Record<Cover, Sky> = {
  clear: { top: "#6fb7ea", bottom: "#d3ebf8", ink: DARK_INK },
  cloud: { top: "#a5b8c7", bottom: "#dbe4ea", ink: DARK_INK },
  wet: { top: "#8ea6b8", bottom: "#bfced8", ink: DARK_INK },
  storm: { top: "#34435a", bottom: "#5a6c82", ink: LIGHT_INK },
  pale: { top: "#c3d1dc", bottom: "#eef3f6", ink: DARK_INK },
  dust: { top: "#d3b98a", bottom: "#efe0bf", ink: DARK_INK },
};

const NIGHT: Record<Cover, Sky> = {
  clear: { top: "#0a1836", bottom: "#27457a", ink: LIGHT_INK },
  cloud: { top: "#1b2838", bottom: "#42546a", ink: LIGHT_INK },
  wet: { top: "#14212f", bottom: "#2f4a5e", ink: LIGHT_INK },
  storm: { top: "#171a2c", bottom: "#3b3f63", ink: LIGHT_INK },
  pale: { top: "#2b3a4d", bottom: "#5d7084", ink: LIGHT_INK },
  dust: { top: "#2d2822", bottom: "#64533c", ink: LIGHT_INK },
};

// Only a mostly clear sky takes on colour when the sun is low.
const DAWN: Sky = { top: "#93b1dd", bottom: "#fbd3b4", ink: DARK_INK };
const DUSK: Sky = { top: "#8a96cf", bottom: "#f7b48c", ink: DARK_INK };

export const ALL_SKIES: Sky[] = [...Object.values(DAY), ...Object.values(NIGHT), DAWN, DUSK];

const TWILIGHT_HOURS = 0.75;

export function skyPhase(weather: CurrentWeather, now: Date): Phase {
  const offset = weather.location.utc_offset_seconds;
  const course = sunCourse(weather.sunrise, weather.sunset, offset);
  // Without a sunrise, trust what the weather service says about day and night.
  if (course === null) return weather.condition.icon.endsWith("-day") ? "day" : "night";

  const hour = cityHour(now, offset);
  if (hoursFromHorizon(course, hour) <= TWILIGHT_HOURS) {
    return sunHeight(course, hour) > sunHeight(course, hour + 0.1) ? "dusk" : "dawn";
  }
  return sunHeight(course, hour) > horizonHeight(course) ? "day" : "night";
}

export function skyFor(weather: CurrentWeather, now: Date): Sky {
  const phase = skyPhase(weather, now);
  const cover = COVER[weather.condition.code];
  if (phase === "dawn" || phase === "dusk") {
    if (cover !== "clear") return DAY[cover];
    return phase === "dawn" ? DAWN : DUSK;
  }
  return phase === "day" ? DAY[cover] : NIGHT[cover];
}
