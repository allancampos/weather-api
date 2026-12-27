import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../api/client";
import { queryKeys } from "../api/queryClient";
import type { Place } from "../api/types";
import { useSession } from "../contexts/session";

/** Asks nothing until `text` is filled in. */
export function useSearchPlaces(text: string) {
  return useQuery({
    queryKey: queryKeys.places(text.toLowerCase()),
    queryFn: ({ signal }) => api.searchPlaces(text, signal),
    enabled: text !== "",
    select: (reply) => reply.data,
  });
}

/**
 * Call the result once, when someone picks a search result. Visitors without an account have no
 * history. A failure is not shown: the person asked for weather, and still gets it.
 */
export function useRecordSearch() {
  const client = useQueryClient();
  const { isLoggedIn } = useSession();
  const { mutate } = useMutation({
    mutationFn: ({ query, place }: { query: string; place: Place }) =>
      api.recordSearch(query, place),
    onSuccess: () => client.invalidateQueries({ queryKey: queryKeys.history }),
  });
  return (query: string, place: Place) => {
    if (isLoggedIn) mutate({ query, place });
  };
}
