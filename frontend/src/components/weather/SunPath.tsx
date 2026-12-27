import { useId } from "react";

import type { CurrentWeather } from "../../api/types";
import { horizonHeight, sunCourse, sunHeight } from "../../lib/sun";
import { cityHour, cityTime } from "../../lib/time";

const STEPS = 96;

/** -1 (lowest) to 1 (highest) as a percentage from the top. The margin leaves room for the dot. */
const fromTop = (height: number): number => 50 - height * 42;
const fromLeft = (hour: number): number => (hour / 24) * 100;

/** The whole day from midnight to midnight, with the sun where it is now. */
export function SunPath({ weather, now }: { weather: CurrentWeather; now: Date }) {
  const clipId = useId();
  const offset = weather.location.utc_offset_seconds;
  const course = sunCourse(weather.sunrise, weather.sunset, offset);

  if (course === null || weather.sunrise === null || weather.sunset === null) {
    return (
      <p className="px-5 pt-8 pb-5 sm:px-8 sm:pb-7">The sun doesn’t rise or set here today.</p>
    );
  }

  const hour = cityHour(now, offset);
  const height = sunHeight(course, hour);
  const horizon = fromTop(horizonHeight(course));
  // Labels go under the arc, where the line does not cross them, unless the day is too short.
  const isLongDay = course.dayLength > 6;
  const isUp = height > horizonHeight(course);
  const path = Array.from({ length: STEPS + 1 }, (_, step) => {
    const at = (step / STEPS) * 24;
    return `${step === 0 ? "M" : "L"}${fromLeft(at)} ${fromTop(sunHeight(course, at))}`;
  }).join("");

  return (
    <figure
      aria-label={`Sunrise ${cityTime(weather.sunrise, offset)}, sunset ${cityTime(weather.sunset, offset)}. The sun is ${isUp ? "up" : "down"} now.`}
      className="relative h-36 sm:h-44"
    >
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="size-full"
        aria-hidden="true"
      >
        <clipPath id={clipId}>
          <rect width="100" height={horizon} />
        </clipPath>
        <rect y={horizon} width="100" height={100 - horizon} fill="currentColor" opacity="0.07" />
        <g fill="none" stroke="currentColor">
          <path d={path} strokeWidth="1.5" opacity="0.35" vectorEffect="non-scaling-stroke" />
          <path
            d={path}
            strokeWidth="2.5"
            clipPath={`url(#${clipId})`}
            vectorEffect="non-scaling-stroke"
          />
          <path
            d={`M0 ${horizon}H100`}
            strokeWidth="1"
            opacity="0.5"
            vectorEffect="non-scaling-stroke"
          />
        </g>
      </svg>
      <span
        aria-hidden="true"
        className={`absolute size-5 -translate-1/2 rounded-full border-2 border-current ${isUp ? "bg-[#ffc94d]" : ""}`}
        style={{ left: `clamp(1rem, ${fromLeft(hour)}%, 100% - 1rem)`, top: `${fromTop(height)}%` }}
      />
      <HorizonLabel hour={course.sunrise} side={isLongDay ? "right" : "left"} top={horizon}>
        {cityTime(weather.sunrise, offset)}
      </HorizonLabel>
      <HorizonLabel hour={course.sunset} side={isLongDay ? "left" : "right"} top={horizon}>
        {cityTime(weather.sunset, offset)}
      </HorizonLabel>
    </figure>
  );
}

type LabelProps = { hour: number; side: "left" | "right"; top: number; children: string };

function HorizonLabel({ hour, side, top, children }: LabelProps) {
  return (
    <span
      aria-hidden="true"
      className={`absolute px-1 pt-1.5 text-sm font-semibold ${side === "left" ? "-translate-x-full" : ""}`}
      style={{ left: `${Math.min(88, Math.max(12, fromLeft(hour)))}%`, top: `${top}%` }}
    >
      {children}
    </span>
  );
}
