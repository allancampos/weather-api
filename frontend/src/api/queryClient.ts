import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "./errors";
import { session } from "./session";

const MINUTE = 60_000;
// Failures that may be over a second later. The backend has already retried OpenWeather itself.
const WORTH_RETRYING = new Set(["network_error", "unexpected_response", "internal_error"]);

export const queryKeys = {
  places: (text: string) => ["places", text] as const,
  weather: ["weather"] as const,
  // Everything that belongs to one person starts with "mine", so logging out can delete it at once.
  mine: ["mine"] as const,
  profile: ["mine", "profile"] as const,
  favourites: ["mine", "favourites"] as const,
  history: ["mine", "history"] as const,
};

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // The backend keeps weather for 10 minutes, so asking sooner returns the same answer.
        staleTime: 10 * MINUTE,
        gcTime: 30 * MINUTE,
        retry: (failures, error) =>
          failures < 1 && error instanceof ApiError && WORTH_RETRYING.has(error.code),
      },
    },
  });
}

/** Without this, the next person to log in on this computer would briefly see the last one's data. */
export function forgetPrivateDataAtLogout(client: QueryClient): () => void {
  return session.subscribe(() => {
    if (session.getStatus() === "authenticated") return;
    void client.cancelQueries({ queryKey: queryKeys.mine });
    client.removeQueries({ queryKey: queryKeys.mine });
  });
}
