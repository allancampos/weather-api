import type { ForecastDay, Units } from "../../api/types";
import { positionIn, precipitationName } from "../../lib/forecast";
import { cityTime } from "../../lib/time";
import { compassPoint, formatTemperature, formatWindSpeed } from "../../lib/units";
import { ConditionIcon } from "./ConditionIcon";

type Props = { day: ForecastDay; units: Units; offsetSeconds: number };

/** One day in steps of three hours. The line shows the temperature; every value is also written out. */
export function DaySteps({ day, units, offsetSeconds }: Props) {
  const temperatures = day.steps.map((step) => step.temperature);
  const range = { min: Math.min(...temperatures), max: Math.max(...temperatures) };
  const count = day.steps.length;
  const tops = temperatures.map((temperature) => 100 - positionIn(range, temperature) * 100);
  const line = tops.map((top, index) => `${((index + 0.5) / count) * 100},${top}`).join(" ");

  return (
    // Focusable, so that people without a mouse can scroll it on a narrow screen.
    <div
      role="region"
      aria-label="Forecast in steps of three hours"
      tabIndex={0}
      className="overflow-x-auto"
    >
      <div className="relative" style={{ minWidth: `${count * 3.75}rem` }}>
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          aria-hidden="true"
          className="absolute inset-x-0 top-28 h-20 w-full overflow-visible text-muted"
        >
          <polyline
            points={line}
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        <ol className="grid auto-cols-fr grid-flow-col text-center">
          {day.steps.map((step, index) => (
            <li key={step.at}>
              <p className="h-6 text-sm text-muted">{cityTime(step.at, offsetSeconds)}</p>
              <ConditionIcon condition={step.condition} className="mx-auto size-9" />
              <span className="sr-only">{step.condition.description}</span>
              <div className="relative mt-13 mb-5 h-20">
                <p
                  className="absolute inset-x-0 -translate-y-8 text-lg font-semibold"
                  style={{ top: `${tops[index] ?? 0}%` }}
                >
                  {formatTemperature(step.temperature)}
                </p>
                <span
                  aria-hidden="true"
                  className="absolute left-1/2 size-2.5 -translate-1/2 rounded-full bg-ink ring-2 ring-page"
                  style={{ top: `${tops[index] ?? 0}%` }}
                />
              </div>
              <p className="text-sm">
                {step.precipitation_chance_percent}%
                <span className="block text-muted">
                  <span className="sr-only">chance of </span>
                  {precipitationName([step])}
                </span>
              </p>
              <p className="mt-2 text-sm">
                {formatWindSpeed(step.wind.speed, units)}
                <span className="block text-muted">
                  {step.wind.direction_degrees === null
                    ? "wind"
                    : `from ${compassPoint(step.wind.direction_degrees)}`}
                </span>
              </p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
