import type { Problem } from "./types";

type Details = {
  code: string;
  status?: number;
  retryAfterSeconds?: number | null;
  fields?: Problem["errors"];
  /** The original error, for the console. */
  cause?: unknown;
};

/** Every failed request becomes one of these, so components only ever check `code`. */
export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly retryAfterSeconds: number | null;
  readonly fields: NonNullable<Problem["errors"]>;

  constructor(message: string, { code, status = 0, retryAfterSeconds, fields, cause }: Details) {
    super(message, { cause });
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.retryAfterSeconds = retryAfterSeconds ?? null;
    this.fields = fields ?? [];
  }
}

/** No answer arrived: the device is offline or the server is down. */
export function networkError(cause?: unknown): ApiError {
  return new ApiError("No answer from the server", { code: "network_error", cause });
}

function isProblem(body: unknown): body is Problem {
  return typeof body === "object" && body !== null && "code" in body && "detail" in body;
}

export function errorFromResponse(response: Response, body: unknown): ApiError {
  // A proxy answers in its own format when the backend behind it is down.
  if (!isProblem(body)) {
    return new ApiError("Unexpected answer", {
      code: "unexpected_response",
      status: response.status,
    });
  }
  const retryAfter = Number.parseInt(response.headers.get("Retry-After") ?? "", 10);
  return new ApiError(body.detail, {
    code: body.code,
    status: response.status,
    retryAfterSeconds: Number.isNaN(retryAfter) ? null : retryAfter,
    fields: body.errors ?? null,
  });
}

const MESSAGES: Record<string, string> = {
  network_error: "Atmos can’t be reached. Check your connection, then try again.",
  unexpected_response: "Atmos isn’t answering properly. Try again in a moment.",
  internal_error: "Something went wrong on our side. Try again in a moment.",
  not_authenticated: "Your session has ended. Log in again to continue.",
  invalid_refresh_token: "Your session has ended. Log in again to continue.",
  invalid_credentials: "The email address or password is wrong.",
  email_taken: "There’s already an account with this email address. Log in instead.",
  database_unavailable: "Accounts are unavailable right now. Try again in a moment.",
  city_not_found: "There’s no known place here. Search for a city instead.",
  already_favourite: "This place is already a favourite.",
  favourite_limit_reached:
    "You have ten favourites, which is the most you can save. Remove one first.",
  favourite_not_found: "This favourite was already removed.",
  provider_timeout: "The weather service took too long to answer. Try again.",
  provider_unavailable: "The weather service can’t be reached. Try again in a moment.",
  provider_bad_response: "The weather service sent something unreadable. Try again in a moment.",
  provider_misconfigured: "Weather is unavailable because of a problem with our setup.",
  validation_error: "Something in this request isn’t valid. Check it and try again.",
};

/** What the person reads. The backend's own text is written for developers. */
export function messageFor(error: unknown): string {
  if (!(error instanceof ApiError)) return "Something went wrong. Reload the page and try again.";
  if (error.code === "rate_limited" || error.code === "provider_quota_exceeded") {
    const seconds = error.retryAfterSeconds ?? 60;
    return `Too many requests. Try again in ${seconds} ${seconds === 1 ? "second" : "seconds"}.`;
  }
  return MESSAGES[error.code] ?? error.message;
}
