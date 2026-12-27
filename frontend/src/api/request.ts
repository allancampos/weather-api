import createClient from "openapi-fetch";

import { ApiError, errorFromResponse, networkError } from "./errors";
import type { paths } from "./schema";

// The same origin as the page. Vite, and later Nginx, passes /api on to the backend.
const API_URL = window.location.origin;

type Send = (request: Request) => Promise<Response>;

/**
 * Paths, parameters and replies are all checked against the backend's own API document.
 *
 * `fetch` is looked up for each request. Otherwise the client would keep the one from before the
 * tests replaced it.
 */
export function createApiClient(send: Send = (request) => fetch(request)) {
  return createClient<paths>({ baseUrl: API_URL, fetch: send });
}

type Result<Data> = { data?: Data; error?: unknown; response: Response };

/** Turns a reply of openapi-fetch into its data or an ApiError, which is what TanStack Query wants. */
export async function unwrap<Data>(request: Promise<Result<Data>>): Promise<Data> {
  let result: Result<Data>;
  try {
    result = await request;
  } catch (error) {
    // An aborted request is not a failure. TanStack Query recognises it.
    if (error instanceof ApiError || (error instanceof Error && error.name === "AbortError")) {
      throw error;
    }
    throw networkError(error);
  }
  if (!result.response.ok) throw errorFromResponse(result.response, result.error);
  return result.data as Data; // 204 has no data, and its generated type says so.
}
