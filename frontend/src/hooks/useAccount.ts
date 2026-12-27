import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";

import { api } from "../api/client";
import { ApiError } from "../api/errors";
import { queryKeys } from "../api/queryClient";
import type { Place } from "../api/types";
import { useSession } from "../contexts/session";
import { toPlace } from "../lib/place";

export function useProfile() {
  const { isLoggedIn } = useSession();
  return useQuery({
    queryKey: queryKeys.profile,
    queryFn: ({ signal }) => api.getProfile(signal),
    enabled: isLoggedIn,
    select: (reply) => reply.data,
  });
}

export function useFavourites() {
  const { isLoggedIn } = useSession();
  return useQuery({
    queryKey: queryKeys.favourites,
    queryFn: ({ signal }) => api.listFavourites(signal),
    enabled: isLoggedIn,
    select: (reply) => reply.data,
  });
}

const reloadFavourites = (client: QueryClient) =>
  client.invalidateQueries({ queryKey: queryKeys.favourites });

export function useAddFavourite() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (place: Place) => api.addFavourite(toPlace(place)),
    // Also after a failure: "already a favourite" means our list was out of date. Returning the
    // promise keeps the button busy until the new list is here.
    onSettled: () => reloadFavourites(client),
  });
}

export function useRemoveFavourite() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      try {
        await api.removeFavourite(id);
      } catch (error) {
        // Removed in another tab, so the person has what they asked for.
        if (error instanceof ApiError && error.code === "favourite_not_found") return;
        throw error;
      }
    },
    onSettled: () => reloadFavourites(client),
  });
}

/** Newest first, one page at a time. */
export function useHistory() {
  const { isLoggedIn } = useSession();
  return useInfiniteQuery({
    queryKey: queryKeys.history,
    queryFn: ({ pageParam, signal }) => api.readHistory(pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.meta.next_cursor,
    enabled: isLoggedIn,
    select: (result) => result.pages.flatMap((page) => page.data),
  });
}
