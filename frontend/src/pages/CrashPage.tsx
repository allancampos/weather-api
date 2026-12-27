import { buttonStyle } from "../components/ui/buttonStyle";

/** For mistakes in our own code, and for a page whose file could not be loaded. */
export function CrashPage() {
  return (
    <main className="mx-auto grid min-h-dvh max-w-prose content-center justify-items-start gap-4 p-6">
      <title>Something went wrong | Atmos</title>
      <h1 className="text-3xl">This page stopped working</h1>
      <p>Reloading usually fixes it. Your favourites and history are safe.</p>
      {/* A real page load, not a router link, to start from a clean state. */}
      <a href={window.location.pathname} className={buttonStyle("primary")}>
        Reload
      </a>
    </main>
  );
}
