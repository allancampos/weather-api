import type { ReactNode } from "react";

import type { CurrentWeather, Units } from "../../api/types";
import { cityTime } from "../../lib/time";
import { compassPoint, formatVisibility, formatWindSpeed } from "../../lib/units";

/** The exact values behind the weather now. */
export function Readings({ weather, units }: { weather: CurrentWeather; units: Units }) {
  const { wind, location, sunrise, sunset, visibility_m } = weather;
  const offset = location.utc_offset_seconds;
  return (
    <dl className="grid grid-cols-2 gap-x-6">
      <Reading name="Wind">
        {formatWindSpeed(wind.speed, units)}
        {wind.direction_degrees !== null && ` from ${compassPoint(wind.direction_degrees)}`}
      </Reading>
      <Reading name="Gusts">
        {wind.gust === null ? "None reported" : formatWindSpeed(wind.gust, units)}
      </Reading>
      <Reading name="Humidity">{weather.humidity_percent}%</Reading>
      <Reading name="Pressure">{weather.pressure_hpa} hPa</Reading>
      <Reading name="Visibility">
        {visibility_m === null ? "Not reported" : formatVisibility(visibility_m, units)}
      </Reading>
      <Reading name="Measured at">{cityTime(weather.observed_at, offset)}</Reading>
      <Reading name="Sunrise">
        {sunrise === null ? "None today" : cityTime(sunrise, offset)}
      </Reading>
      <Reading name="Sunset">{sunset === null ? "None today" : cityTime(sunset, offset)}</Reading>
    </dl>
  );
}

function Reading({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="border-t border-line py-3">
      <dt className="text-sm text-muted">{name}</dt>
      <dd className="text-lg font-semibold">{children}</dd>
    </div>
  );
}
