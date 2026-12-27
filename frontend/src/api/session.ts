import { ApiError, networkError } from "./errors";
import { createApiClient, unwrap } from "./request";
import type { Credentials } from "./types";

/**
 * - `restoring`: the page has just loaded and we are asking whether there is a session
 * - `unavailable`: we could not find out, because the server did not answer
 */
export type SessionStatus = "restoring" | "anonymous" | "authenticated" | "unavailable";

type RefreshResult = "renewed" | "ended" | "failed";

// Scripts cannot see the login cookie. This note says that one probably exists, so visitors without
// an account skip a request that would fail. It changes at each login, which tells other open tabs.
const NOTE = "atmos.session";

const auth = createApiClient();

/**
 * Holds the access token, in memory only: a script injected into the page finds nothing in storage.
 * It lives outside React because the API client needs it too.
 */
class Session {
  #status: SessionStatus = readNote() === null ? "anonymous" : "restoring";
  #accessToken: string | null = null;
  #refreshing: Promise<RefreshResult> | null = null;
  // Goes up when someone logs in or out, so that an answer to an older question is ignored.
  #generation = 0;
  readonly #listeners = new Set<() => void>();

  get accessToken(): string | null {
    return this.#accessToken;
  }

  // Arrow functions, because React calls these without `session.` in front.
  readonly getStatus = (): SessionStatus => this.#status;

  readonly subscribe = (listener: () => void): (() => void) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  async logIn(credentials: Credentials): Promise<void> {
    const { data } = await unwrap(auth.POST("/api/v1/auth/login", { body: credentials }));
    this.#generation += 1;
    this.#refreshing = null;
    this.#accessToken = data.access_token;
    writeNote(Date.now().toString());
    this.#setStatus("authenticated");
  }

  /** Throws when the server cannot be told, because the cookie would then log the person back in. */
  async logOut(): Promise<void> {
    await unwrap(auth.POST("/api/v1/auth/logout"));
    this.end();
  }

  /** Forget the session on this side only. */
  end(): void {
    this.#generation += 1;
    this.#refreshing = null;
    this.#accessToken = null;
    writeNote(null);
    this.#setStatus("anonymous");
  }

  /** Called when the page loads, and by the "Try again" button after that failed. */
  async restore(): Promise<void> {
    if (readNote() === null) {
      this.end();
      return;
    }
    this.#setStatus("restoring");
    const generation = this.#generation;
    const result = await this.refresh();
    if (result === "failed" && generation === this.#generation) this.#setStatus("unavailable");
  }

  /** Requests that fail together share one refresh. */
  refresh(): Promise<RefreshResult> {
    this.#refreshing ??= this.#refresh(this.#generation);
    return this.#refreshing;
  }

  async #refresh(generation: number): Promise<RefreshResult> {
    try {
      const { data } = await unwrap(auth.POST("/api/v1/auth/refresh"));
      if (generation !== this.#generation) return "failed";
      this.#accessToken = data.access_token;
      this.#setStatus("authenticated");
      return "renewed";
    } catch (error) {
      if (generation !== this.#generation) return "failed";
      // Only a clear "no" ends the session. A server that is down for a moment does not.
      if (!(error instanceof ApiError) || error.status !== 401) return "failed";
      this.end();
      return "ended";
    } finally {
      if (generation === this.#generation) this.#refreshing = null;
    }
  }

  /** Someone logged in or out in another tab. The cookie is shared, so this tab has to follow. */
  readonly followOtherTabs = (event: StorageEvent): void => {
    if (event.key !== NOTE && event.key !== null) return;
    this.#generation += 1;
    this.#refreshing = null;
    this.#accessToken = null;
    void this.restore();
  };

  #setStatus(status: SessionStatus): void {
    this.#status = status;
    for (const listener of this.#listeners) listener();
  }
}

function readNote(): string | null {
  try {
    return localStorage.getItem(NOTE);
  } catch {
    return null; // Storage is blocked. Reloading the page then logs the person out.
  }
}

function writeNote(value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(NOTE);
    else localStorage.setItem(NOTE, value);
  } catch {
    // Storage is blocked. See readNote.
  }
}

export const session = new Session();

/** For protected requests: adds the access token, and renews it once when it has expired. */
export async function fetchWithSession(request: Request): Promise<Response> {
  // A request body can be read only once, so keep a copy for the second attempt.
  const copy = request.clone();
  const tokenUsed = session.accessToken;
  const response = await fetch(withToken(request, tokenUsed));
  if (response.status !== 401) return response;

  // Another request may have renewed the token while this one was on its way.
  const isRenewedAlready = session.accessToken !== null && session.accessToken !== tokenUsed;
  const result = isRenewedAlready ? "renewed" : await session.refresh();
  if (result === "failed") throw networkError();
  return result === "renewed" ? fetch(withToken(copy, session.accessToken)) : response;
}

function withToken(request: Request, token: string | null): Request {
  if (token !== null) request.headers.set("Authorization", `Bearer ${token}`);
  return request;
}
