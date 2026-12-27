import type { ReactNode } from "react";

import type { CurrentWeather, Place, WeatherMeta } from "../../api/types";
import { useNow } from "../../hooks/useNow";
import { regionOf } from "../../lib/place";
import { skyFor } from "../../lib/sky";
import { cityTime, cityWeekday } from "../../lib/time";
import { formatTemperature } from "../../lib/units";
import { ConditionIcon } from "./ConditionIcon";
import { skyStyle } from "./skyStyle";
import { SunPath } from "./SunPath";

type Props = {
  place: Place;
  weather: CurrentWeather;
  meta: WeatherMeta;
  /** For example the favourite button. */
  action?: ReactNode;
};

/** The weather now, on a panel that has the colour of the sky over that place at this moment. */
export function SkyPanel({ place, weather, meta, action }: Props) {
  const now = useNow();
  const offset = weather.location.utc_offset_seconds;
  return (
    <section
      aria-label={`Weather now in ${place.name}`}
      className="overflow-hidden rounded-3xl"
      style={skyStyle(skyFor(weather, now))}
    >
      <div className="grid gap-8 px-5 pt-5 sm:px-8 sm:pt-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-4xl">{place.name}</h1>
            <p className="mt-1">{regionOf(place)}</p>
            <p className="mt-1">
              {cityWeekday(now, offset)} {cityTime(now, offset)}
            </p>
          </div>
          {action}
        </div>
        <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
          <p className="numeral text-[7rem] sm:text-[10rem]">
            {formatTemperature(weather.temperature)}
            <span className="sr-only">{meta.units === "imperial" ? "Fahrenheit" : "Celsius"}</span>
          </p>
          <div className="pb-1">
            <ConditionIcon condition={weather.condition} className="mb-1 size-12" />
            <p className="text-xl font-semibold first-letter:uppercase">
              {weather.condition.description}
            </p>
            <p>Feels like {formatTemperature(weather.feels_like)}</p>
          </div>
        </div>
        {meta.stale && (
          <p role="status" className="max-w-prose font-semibold">
            The weather service isn’t answering. This is the last weather we have, from{" "}
            {cityTime(meta.fetched_at, offset)} local time.
          </p>
        )}
      </div>
      <SunPath weather={weather} now={now} />
    </section>
  );
}
