import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { PreferencesProvider } from "./contexts/PreferencesProvider";
import { SessionProvider } from "./contexts/SessionProvider";

/** What every page can use. Tests wrap components in this too. */
export function Providers({ client, children }: { client: QueryClient; children: ReactNode }) {
  return (
    <QueryClientProvider client={client}>
      <SessionProvider>
        <PreferencesProvider>{children}</PreferencesProvider>
      </SessionProvider>
    </QueryClientProvider>
  );
}
