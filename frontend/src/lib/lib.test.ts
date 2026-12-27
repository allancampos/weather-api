import { describe, expect, it, test } from "vitest";

import { currentWeather, DUBLIN } from "../test/data";
import { positionIn, precipitationName, temperatureColour } from "./forecast";
import { readCoordinates, regionOf } from "./place";
import { ALL_SKIES, skyPhase } from "./sky";
import { horizonHeight, sunCourse, sunHeight } from "./sun";
import { cityHour, cityTime, dayName } from "./time";
import { compassPoint, formatTemperature, formatVisibility, fromCelsius, toCelsius } from "./units";

describe("units", () => {
  test.each([
    [8.4, "8°"],
    [-3.6, "−4°"],
    [-0.4, "0°"],
  ])("writes %d as %s", (value, text) => {
    expect(formatTemperature(value)).toBe(text);
  });

  it("converts both ways", () => {
    expect(fromCelsius(100, "imperial")).toBe(212);
    expect(toCelsius(32, "imperial")).toBe(0);
    expect(fromCelsius(8.4, "metric")).toBe(8.4);
  });

  test.each([
    [0, "N"],
    [230, "SW"],
    [350, "N"],
  ])("calls %d degrees %s", (degrees, point) => {
    expect(compassPoint(degrees)).toBe(point);
  });

  it("says when visibility is at the limit of what is measured", () => {
    expect(formatVisibility(10_000, "metric")).toBe("10 km or more");
    expect(formatVisibility(400, "metric")).toBe("0.4 km");
    expect(formatVisibility(10_000, "imperial")).toBe("6.2 mi or more");
  });
});

describe("precipitation", () => {
  test.each([
    [["cloudy", "rain"], "rain"],
    [["cloudy", "snow"], "snow"],
    // In British English, sleet is rain and snow together.
    [["snow", "rain"], "sleet"],
    [["sleet"], "sleet"],
    // A dry forecast still has a small chance of something.
    [["clear"], "rain"],
  ] as const)("calls %j %s", (codes, name) => {
    expect(precipitationName(codes.map((code) => ({ condition: { code } })))).toBe(name);
  });
});

describe("time in a city", () => {
  const TOKYO = 9 * 3600;
  const NEW_YORK = -5 * 3600;

  it("uses the clock of the city", () => {
    expect(cityTime("2026-12-26T21:50:00Z", TOKYO)).toBe("06:50");
    expect(cityHour("2026-12-26T02:30:00Z", NEW_YORK)).toBe(21.5);
  });

  it("knows that it can be tomorrow there", () => {
    const now = new Date("2026-12-26T21:50:00Z");
    expect(dayName("2026-12-27", now, TOKYO)).toBe("Today");
    expect(dayName("2026-12-27", now, 0)).toBe("Sunday");
  });
});

describe("places", () => {
  it("leaves out a state that repeats the city", () => {
    expect(regionOf(DUBLIN)).toBe("Leinster, Ireland");
    expect(regionOf({ ...DUBLIN, state: "Dublin" })).toBe("Ireland");
    expect(regionOf({ ...DUBLIN, state: null })).toBe("Ireland");
  });

  test.each([
    ["53.3498", "-6.2603", { latitude: 53.3498, longitude: -6.2603 }],
    ["53.34976", "-0.00001", { latitude: 53.3498, longitude: 0 }],
    ["91", "0", null],
    ["0", "181", null],
    ["north", "0", null],
    ["", "0", null],
  ])("reads %s, %s", (lat, lon, expected) => {
    expect(readCoordinates(lat, lon)).toEqual(expected);
  });
});

describe("sun", () => {
  it("puts sunrise and sunset exactly on the horizon", () => {
    const course = sunCourse("2026-06-21T03:57:00Z", "2026-06-21T20:57:00Z", 3600);
    if (course === null) throw new Error("expected a course");
    expect(sunHeight(course, course.sunrise)).toBeCloseTo(horizonHeight(course));
    expect(sunHeight(course, course.sunset)).toBeCloseTo(horizonHeight(course));
    expect(sunHeight(course, course.noon)).toBe(1);
  });

  it("has no course when the sun stays up or down", () => {
    expect(sunCourse(null, null, 0)).toBeNull();
  });
});

describe("sky", () => {
  test.each([
    ["03:00", "night"],
    ["08:30", "dawn"],
    ["12:00", "day"],
    ["16:20", "dusk"],
    ["23:00", "night"],
  ])("at %s it is %s", (time, phase) => {
    expect(skyPhase(currentWeather(), new Date(`2026-12-26T${time}:00Z`))).toBe(phase);
  });

  it("trusts the weather service when the sun does not rise", () => {
    const weather = currentWeather({
      sunrise: null,
      sunset: null,
      condition: { code: "clear", description: "clear sky", icon: "clear-night" },
    });
    expect(skyPhase(weather, new Date("2026-12-26T12:00:00Z"))).toBe("night");
  });

  // WCAG asks for at least 4.5 between text and its background.
  test.each(ALL_SKIES)("text is readable on $top to $bottom", ({ top, bottom, ink }) => {
    expect(contrast(top, ink)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(bottom, ink)).toBeGreaterThanOrEqual(4.5);
  });
});

describe("temperature bars", () => {
  it("means the same temperature by a colour in both units", () => {
    expect(temperatureColour(50, "imperial")).toBe(temperatureColour(10, "metric"));
    expect(temperatureColour(-30, "metric")).toBe(temperatureColour(0, "metric"));
  });

  it("does not divide by zero when every day is equally warm", () => {
    expect(positionIn({ min: 5, max: 5 }, 5)).toBe(0.5);
  });
});

function contrast(a: string, b: string): number {
  const [light = 0, dark = 0] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

function luminance(hex: string): number {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((start) => {
    const channel = Number.parseInt(hex.slice(start, start + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
