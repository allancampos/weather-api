import type { Forecast, ForecastDay, Units } from "../../api/types";
import { useNow } from "../../hooks/useNow";
import {
  positionIn,
  precipitationName,
  temperatureColour,
  weekRange,
  type Range,
} from "../../lib/forecast";
import { dayName } from "../../lib/time";
import { formatTemperature } from "../../lib/units";
import { ConditionIcon } from "./ConditionIcon";

type Props = {
  forecast: Forecast;
  units: Units;
  /** With these two, each day becomes a button. */
  selected?: string;
  onSelect?: (date: string) => void;
};

/** One row per day. All bars share one scale, so a warmer day lies further to the right. */
export function FiveDays({ forecast, units, selected, onSelect }: Props) {
  const now = useNow();
  const range = weekRange(forecast.days);
  return (
    <ol className="divide-y divide-line border-y border-line">
      {forecast.days.map((day) => {
        const name = dayName(day.date, now, forecast.location.utc_offset_seconds);
        const row = <DayRow day={day} name={name} range={range} units={units} />;
        return (
          <li key={day.date}>
            {onSelect === undefined ? (
              <div className="py-3">{row}</div>
            ) : (
              <button
                type="button"
                aria-pressed={day.date === selected}
                onClick={() => onSelect(day.date)}
                className="w-full rounded-lg px-3 py-3 text-left hover:bg-track aria-pressed:bg-surface aria-pressed:outline-2 aria-pressed:outline-ink"
              >
                {row}
              </button>
            )}
          </li>
        );
      })}
    </ol>
  );
}

type RowProps = { day: ForecastDay; name: string; range: Range; units: Units };

function DayRow({ day, name, range, units }: RowProps) {
  const left = positionIn(range, day.temperature_min) * 100;
  const right = 100 - positionIn(range, day.temperature_max) * 100;
  const colours = [day.temperature_min, day.temperature_max].map((t) =>
    temperatureColour(t, units),
  );
  const precipitation = precipitationName(day.steps);
  return (
    <span className="grid grid-cols-[6.5rem_2.25rem_1fr] items-center gap-x-3 sm:grid-cols-[7.5rem_2.25rem_5rem_1fr]">
      <span>
        <span className="block font-semibold">{name}</span>
        <span className="block text-sm text-muted sm:hidden">
          {day.precipitation_chance_percent}% <span className="sr-only">chance of </span>
          {precipitation}
        </span>
      </span>
      <span>
        <ConditionIcon condition={day.condition} className="size-9" />
        <span className="sr-only">{day.condition.description}</span>
      </span>
      <span className="hidden text-sm text-muted sm:block">
        {day.precipitation_chance_percent}% <span className="sr-only">chance of </span>
        {precipitation}
      </span>
      <span className="grid grid-cols-[2.25rem_1fr_2.25rem] items-center gap-2">
        <span className="text-right text-muted">
          <span className="sr-only">Low </span>
          {formatTemperature(day.temperature_min)}
        </span>
        <span aria-hidden="true" className="relative h-1.5 rounded-full bg-track">
          <span
            className="absolute inset-y-0 min-w-1.5 rounded-full"
            style={{
              left: `${left}%`,
              right: `${right}%`,
              backgroundImage: `linear-gradient(to right, ${colours.join(", ")})`,
            }}
          />
        </span>
        <span className="font-semibold">
          <span className="sr-only">High </span>
          {formatTemperature(day.temperature_max)}
        </span>
      </span>
    </span>
  );
}
