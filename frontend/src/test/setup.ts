import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll, vi } from "vitest";

import { session } from "../api/session";
import { server } from "./server";

// jsdom has no layout, so it knows nothing about screens and scrolling.
vi.stubGlobal("matchMedia", (query: string) =>
  Object.assign(new EventTarget(), { matches: false, media: query }),
);
vi.stubGlobal("scrollTo", () => undefined);

// A request without a handler fails the test, so no test can reach a real server by accident.
beforeAll(() => server.listen({ onUnhandledFrame: "error" }));

afterEach(() => {
  cleanup();
  session.end();
  localStorage.clear();
  server.resetHandlers();
});

afterAll(() => server.close());
