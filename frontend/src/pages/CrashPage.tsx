import { buttonStyle } from "../components/ui/buttonStyle";

/** For mistakes in our own code, and for a page whose file could not be loaded. */
export function CrashPage() {
  // Each page is a file of its own, which the browser cannot fetch without a connection.
  const [title, advice] = navigator.onLine
    ? [
        "This page stopped working",
        "Reloading usually fixes it. Your favourites and history are safe.",
      ]
    : ["You’re offline", "Check your connection, then reload this page."];
  return (
    <main className="mx-auto grid min-h-dvh max-w-prose content-center justify-items-start gap-4 p-6">
      <title>{`${title} | Atmos`}</title>
      <h1 className="text-3xl">{title}</h1>
      <p>{advice}</p>
      {/* A real page load, not a router link, to start from a clean state. */}
      <a href={window.location.pathname} className={buttonStyle("primary")}>
        Reload
      </a>
    </main>
  );
}
