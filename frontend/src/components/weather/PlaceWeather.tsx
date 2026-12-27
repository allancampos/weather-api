import { useState, type ReactNode } from "react";
import { Link } from "react-router";

import type { Coordinates, CurrentWeather, Forecast, Place, Units } from "../../api/types";
import { useCurrentWeather, useForecast } from "../../hooks/useWeather";
import { weatherPath } from "../../lib/place";
import { FavouriteButton } from "../places/FavouriteButton";
import { ErrorNotice, Loading } from "../ui/Notices";
import { DaySteps } from "./DaySteps";
import { FiveDays } from "./FiveDays";
import { Readings } from "./Readings";
import { SkyPanel } from "./SkyPanel";

type Props = {
  where: Coordinates;
  /** The name the person picked. Without it, the name that belongs to the coordinates is used. */
  place: Place | null;
  /** `summary` leaves out the steps of three hours and links to them. */
  detail: "summary" | "full";
};

/** Everything about one place. The two requests load, fail and retry separately. */
export function PlaceWeather({ where, place, detail }: Props) {
  const current = useCurrentWeather(where);
  const forecast = useForecast(where);
  return (
    <div className="grid gap-10">
      {current.data !== undefined ? (
        <SkyPanel
          place={place ?? current.data.data.location}
          weather={current.data.data}
          meta={current.data.meta}
          action={<FavouriteButton place={place ?? current.data.data.location} />}
        />
      ) : current.isError ? (
        <div className="grid gap-6">
          {/* The panel holds the heading of the page. Without it, screen readers still need one. */}
          <h1 className="text-3xl">{place?.name ?? "Weather"}</h1>
          <ErrorNotice error={current.error} onRetry={current.refetch} />
        </div>
      ) : (
        <Loading label="Loading the weather" className="h-112 rounded-3xl" />
      )}

      <div className="grid items-start gap-10 lg:grid-cols-[3fr_2fr] lg:gap-14">
        <Section title="Next five days">
          {forecast.data !== undefined ? (
            <ForecastDetail
              forecast={forecast.data.data}
              units={forecast.data.meta.units}
              detail={detail}
            />
          ) : forecast.isError ? (
            <ErrorNotice error={forecast.error} onRetry={forecast.refetch} />
          ) : (
            <Loading label="Loading the forecast" className="h-80" />
          )}
          {detail === "summary" && (
            <Link
              to={weatherPath(where)}
              state={place === null ? null : { place }}
              className="font-semibold underline underline-offset-4"
            >
              See every three hours
            </Link>
          )}
        </Section>
        <CurrentDetail weather={current.data?.data} units={current.data?.meta.units} />
      </div>
    </div>
  );
}

type CurrentDetailProps = { weather: CurrentWeather | undefined; units: Units | undefined };

/** Shows nothing without data: the sky panel above already says that it is loading or failed. */
function CurrentDetail({ weather, units }: CurrentDetailProps) {
  if (weather === undefined || units === undefined) return null;
  return (
    <Section title="Right now">
      <Readings weather={weather} units={units} />
    </Section>
  );
}

type ForecastDetailProps = { forecast: Forecast; units: Units; detail: Props["detail"] };

function ForecastDetail({ forecast, units, detail }: ForecastDetailProps) {
  const [picked, setPicked] = useState<string | null>(null);
  if (detail === "summary") return <FiveDays forecast={forecast} units={units} />;

  // The picked day can disappear when midnight passes and a new forecast arrives.
  const day = forecast.days.find(({ date }) => date === picked) ?? forecast.days[0];
  if (day === undefined) return <FiveDays forecast={forecast} units={units} />;
  return (
    <div className="grid gap-8">
      <FiveDays forecast={forecast} units={units} selected={day.date} onSelect={setPicked} />
      <DaySteps day={day} units={units} offsetSeconds={forecast.location.utc_offset_seconds} />
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid min-w-0 gap-4">
      <h2 className="text-xl">{title}</h2>
      {children}
    </section>
  );
}
