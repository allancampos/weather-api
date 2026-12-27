import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { queryKeys } from "../api/queryClient";
import type { Coordinates, Units } from "../api/types";
import { usePreferences } from "../contexts/preferences";

function weatherKey(kind: "current" | "forecast", where: Coordinates, units: Units) {
  return [...queryKeys.weather, kind, where.latitude, where.longitude, units] as const;
}

type WeatherKey = ReturnType<typeof weatherKey>;

/**
 * After switching units, keep showing the old numbers until the new ones arrive. They are never
 * mislabelled, because components read the units from the reply. Another place starts empty.
 */
const samePlace =
  (where: Coordinates) =>
  <Data>(previous: Data | undefined, query?: { queryKey: WeatherKey }) => {
    const key = query?.queryKey;
    return key?.[2] === where.latitude && key[3] === where.longitude ? previous : undefined;
  };

export function useCurrentWeather(where: Coordinates) {
  const { units } = usePreferences();
  return useQuery({
    queryKey: weatherKey("current", where, units),
    queryFn: () => api.getCurrent({ where, units }),
    placeholderData: samePlace(where),
  });
}

export function useForecast(where: Coordinates) {
  const { units } = usePreferences();
  return useQuery({
    queryKey: weatherKey("forecast", where, units),
    queryFn: () => api.getForecast({ where, units }),
    placeholderData: samePlace(where),
  });
}
