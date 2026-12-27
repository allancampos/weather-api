import { useLocation, useParams } from "react-router";

import { PlaceWeather } from "../components/weather/PlaceWeather";
import { useCurrentWeather } from "../hooks/useWeather";
import type { Coordinates } from "../api/types";
import { isSamePlace, readCoordinates, readPlaceState } from "../lib/place";
import { NotFoundPage } from "./NotFoundPage";

/** The address holds the coordinates, so it can be shared, saved and reloaded. */
export function WeatherPage() {
  const { lat, lon } = useParams();
  const where = readCoordinates(lat, lon);
  if (where === null) return <NotFoundPage />;
  // A new key for each place, so the chosen day of the last one is forgotten.
  return <WeatherAt key={`${where.latitude},${where.longitude}`} where={where} />;
}

function WeatherAt({ where }: { where: Coordinates }) {
  const location = useLocation();
  const picked = readPlaceState(location.state);
  const place = picked !== null && isSamePlace(picked, where) ? picked : null;
  const { data } = useCurrentWeather(where);
  const name = place?.name ?? data?.data.location.name;
  return (
    <>
      <title>{name === undefined ? "Weather | Atmos" : `Weather in ${name} | Atmos`}</title>
      <PlaceWeather where={where} place={place} detail="full" />
    </>
  );
}
