import { Link } from "react-router";

import type { HistoryEntry } from "../../api/types";
import { usePreferences } from "../../contexts/preferences";
import { regionOf, weatherPath } from "../../lib/place";
import { visitorDateTime } from "../../lib/time";
import { formatTemperature, fromCelsius } from "../../lib/units";

/** Earlier searches, with the temperature at the time of each search. */
export function SearchList({ entries }: { entries: HistoryEntry[] }) {
  const { units } = usePreferences();
  return (
    <ul className="divide-y divide-line border-y border-line">
      {entries.map(({ id, place, query, searched_at, temperature_celsius }) => (
        <li key={id}>
          <Link
            to={weatherPath(place)}
            state={{ place }}
            className="flex items-center justify-between gap-4 py-3 hover:bg-track"
          >
            <span className="min-w-0">
              <span className="block font-semibold">
                {place.name}
                <span className="font-normal text-muted">, {regionOf(place)}</span>
              </span>
              <span className="block text-sm text-muted">
                Searched “{query}” on {visitorDateTime(searched_at)}
              </span>
            </span>
            {temperature_celsius !== null && (
              <span className="text-lg font-semibold">
                <span className="sr-only">It was </span>
                {formatTemperature(fromCelsius(temperature_celsius, units))}
              </span>
            )}
          </Link>
        </li>
      ))}
    </ul>
  );
}
