import type { ReactNode } from "react";

import type { Condition, ConditionCode } from "../../api/types";

const SUN = (
  <>
    <circle cx="24" cy="24" r="8" />
    <path d="M24 7v4M24 37v4M7 24h4M37 24h4M12 12l2.8 2.8M33.2 33.2 36 36M36 12l-2.8 2.8M14.8 33.2 12 36" />
  </>
);
const MOON = <path d="M35.5 28.5A14 14 0 1 1 21 9.5a11 11 0 0 0 14.5 19Z" />;
const SMALL_SUN = (
  <path d="M23 13.5a8 8 0 1 1 14 7.4M29.5 3.5v3M41 7.5l-2.2 2.2M44.5 18.5h-3M18 7.5l2.2 2.2" />
);
const SMALL_MOON = <path d="M27 14.5A10 10 0 0 1 33 5a8 8 0 0 0 9.5 10.5 10 10 0 0 1-4 5.5" />;
const LOW_CLOUD = <path d="M14 40a8 8 0 0 1-.6-16A11 11 0 0 1 34 25.2 7.5 7.5 0 0 1 33.5 40Z" />;
const HIGH_CLOUD = <path d="M14 31a8 8 0 0 1-.6-16A11 11 0 0 1 34 16.2 7.5 7.5 0 0 1 33.5 31Z" />;

const SHAPES: Record<ConditionCode, { day: ReactNode; night?: ReactNode }> = {
  clear: { day: SUN, night: MOON },
  partly_cloudy: {
    day: (
      <>
        {SMALL_SUN}
        {LOW_CLOUD}
      </>
    ),
    night: (
      <>
        {SMALL_MOON}
        {LOW_CLOUD}
      </>
    ),
  },
  cloudy: {
    day: (
      <>
        {LOW_CLOUD}
        <path d="M25 12a9 9 0 0 1 15.5 6A7 7 0 0 1 42.5 30" />
      </>
    ),
  },
  drizzle: {
    day: (
      <>
        {HIGH_CLOUD}
        <path d="M17 37v1M25 40v1M33 37v1" />
      </>
    ),
  },
  rain: {
    day: (
      <>
        {HIGH_CLOUD}
        <path d="m17 36-2.5 6M25.5 36 23 42M34 36l-2.5 6" />
      </>
    ),
  },
  sleet: {
    day: (
      <>
        {HIGH_CLOUD}
        <path d="m17 36-2.5 6M34 36l-2.5 6M24.5 38v.01M23.5 43v.01" />
      </>
    ),
  },
  snow: {
    day: (
      <>
        {HIGH_CLOUD}
        <path d="M16 37v.01M24 37v.01M32 37v.01M20 42v.01M28 42v.01" strokeWidth="4" />
      </>
    ),
  },
  thunderstorm: {
    day: (
      <>
        {HIGH_CLOUD}
        <path d="m26 27-5 8h6l-4 8" />
      </>
    ),
  },
  fog: { day: <path d="M10 14h22M16 21h24M8 28h26M14 35h20" /> },
  haze: {
    day: (
      <>
        <path d="M16 24a8 8 0 0 1 16 0M24 9v3M10 24h2M36 24h2M14 14l2 2M34 14l-2 2" />
        <path d="M10 31h28M16 38h16" />
      </>
    ),
  },
  dust: {
    day: (
      <>
        <path d="M8 18h20a5 5 0 1 0-4.5-7M8 26h28a5 5 0 1 1-4.5 7M8 34h13" />
        <path d="M36 17v.01M41 21v.01M27 40v.01" strokeWidth="4" />
      </>
    ),
  },
  squall: { day: <path d="M8 18h20a5 5 0 1 0-4.5-7M8 26h28a5 5 0 1 1-4.5 7M8 34h13" /> },
  tornado: { day: <path d="M9 10h30M13 17h23M17 24h15M20 31h9M23 38h3" /> },
};

/** Our own icons, chosen by our own condition codes. Decorative: the condition is always named too. */
export function ConditionIcon({
  condition,
  className,
}: {
  condition: Condition;
  className: string;
}) {
  const shape = SHAPES[condition.code];
  const isNight = condition.icon.endsWith("-night");
  return (
    <svg
      viewBox="0 0 48 48"
      aria-hidden="true"
      className={`shrink-0 ${className}`}
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {isNight ? (shape.night ?? shape.day) : shape.day}
    </svg>
  );
}
