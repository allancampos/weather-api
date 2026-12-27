import { Link } from "react-router";

import { messageFor } from "../../api/errors";
import type { Place } from "../../api/types";
import { useCurrentWeather } from "../../hooks/useWeather";
import { useNow } from "../../hooks/useNow";
import { regionOf, toPlace, weatherPath } from "../../lib/place";
import { skyFor } from "../../lib/sky";
import { cityTime } from "../../lib/time";
import { formatTemperature } from "../../lib/units";
import { ConditionIcon } from "../weather/ConditionIcon";
import { skyStyle } from "../weather/skyStyle";

/** One place in the colour of its own sky. The place stays usable while the weather is missing. */
export function SkyTile({ place, className = "" }: { place: Place; className?: string }) {
  const now = useNow();
  const { data, error } = useCurrentWeather(place);
  const weather = data?.data;
  return (
    <Link
      to={weatherPath(place)}
      state={{ place: toPlace(place) }}
      className={`flex min-h-36 flex-col justify-between gap-4 rounded-2xl p-4 ${weather === undefined ? "bg-track" : ""} ${className}`}
      style={weather === undefined ? undefined : skyStyle(skyFor(weather, now))}
    >
      <span>
        <span className="block text-lg leading-tight font-semibold">{place.name}</span>
        <span className="block text-sm">
          {weather === undefined
            ? regionOf(place)
            : cityTime(now, weather.location.utc_offset_seconds)}
        </span>
      </span>
      {weather !== undefined ? (
        <span className="flex items-end justify-between gap-2">
          <span className="numeral text-5xl">{formatTemperature(weather.temperature)}</span>
          <span>
            <ConditionIcon condition={weather.condition} className="size-9" />
            <span className="sr-only">{weather.condition.description}</span>
          </span>
        </span>
      ) : (
        <span className="text-sm">{error === null ? "Loading weather…" : messageFor(error)}</span>
      )}
    </Link>
  );
}
